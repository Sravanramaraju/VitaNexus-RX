from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import warnings

import joblib
import numpy as np

from vitanexus_ml.config import ARTIFACT_ROOT, REPORT_ROOT
from vitanexus_ml.conformal.split import prediction_set
from vitanexus_ml.models.metrics import bootstrap_interval
from vitanexus_ml.normalization import normalize_sex
from vitanexus_ml.terminology import ClinicalTerminologyBridge, ResolutionResult


class ArtifactsUnavailable(RuntimeError):
    """Raised when the full LightGBM runtime bundle cannot be used safely."""


def _lightgbm_probability(model, matrix) -> float:
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="X does not have valid feature names, but LGBMClassifier was fitted with feature names",
        )
        return float(model.predict_proba(matrix)[0, 1])


def _read_json(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ArtifactsUnavailable(f"Could not read required runtime metadata: {path.name}") from error


def _full_manifest(path: Path) -> dict:
    manifest = _read_json(path)
    if not manifest:
        raise ArtifactsUnavailable("Full LightGBM training manifest is missing.")
    if manifest.get("fastMode") is not False or manifest.get("fullFinalData") is not True:
        raise ArtifactsUnavailable("Runtime rejects smoke or partial LightGBM artifacts.")
    if int(manifest.get("config", {}).get("bootstrap_replicas", 0)) != 20:
        raise ArtifactsUnavailable("Runtime requires exactly 20 configured LightGBM bootstrap replicas.")
    return manifest


def _conformal_interpretation(labels: list[str]) -> tuple[str, str]:
    if not labels:
        return "UNAVAILABLE", "The conformal prediction set was empty; clinician review is required."
    if len(labels) == 2:
        return "AMBIGUOUS", "Both outcome classes remain plausible at the configured conformal coverage."
    if labels[0] == "SERIOUS_OUTCOME":
        return "FOCUSED_SERIOUS_OUTCOME", "The prediction set is focused on the serious-outcome class."
    return "FOCUSED_NO_DOCUMENTED_SERIOUS_OUTCOME", "The prediction set is focused on the no-documented-serious-outcome class."


class LightGBMPredictor:
    """Cached, full-artifact-only inference for overall FAERS adverse risk.

    HGNN is intentionally absent: it remains a future, supplementary,
    event-level model and must not gate or alter overall-risk inference.
    """

    def __init__(self, artifact_root: Path = ARTIFACT_ROOT, report_root: Path = REPORT_ROOT):
        self.artifact_root = Path(artifact_root)
        self.manifest = _full_manifest(self.artifact_root / "training_manifest.json")
        serious_path = self.artifact_root / "serious_outcome.joblib"
        if not serious_path.exists():
            raise ArtifactsUnavailable("Full LightGBM model artifact is missing.")
        self.serious = joblib.load(serious_path)
        if self.serious.get("fastMode") is not False:
            raise ArtifactsUnavailable("Runtime rejects a smoke-mode LightGBM model artifact.")
        replica_paths = sorted((self.artifact_root / "bootstrap").glob("replica_*.joblib"))
        expected_names = [f"replica_{index:02d}.joblib" for index in range(20)]
        if len(replica_paths) != 20 or [path.name for path in replica_paths] != expected_names:
            raise ArtifactsUnavailable("Runtime requires 20 contiguous LightGBM bootstrap replicas.")
        self.bootstrap = [joblib.load(path) for path in replica_paths]
        self._validate_feature_schema()
        builder = self.serious["featureBuilder"]
        self.bridge = ClinicalTerminologyBridge(
            candidate_vocab=builder.candidate_vocabulary,
            medication_vocab=builder.medication_vocabulary,
            indication_vocab=builder.indication_vocabulary,
        )
        # report_root remains an accepted constructor argument for compatibility
        # with existing callers. Runtime ranking consumes calibrated probabilities,
        # not an offline-selected binary operating cutoff.
        _ = report_root

    def _validate_feature_schema(self) -> None:
        builder = self.serious.get("featureBuilder")
        model = self.serious.get("model")
        if builder is None or model is None or not hasattr(builder, "feature_names"):
            raise ArtifactsUnavailable("LightGBM feature-builder artifact is incomplete.")
        expected = len(builder.feature_names)
        model_features = int(getattr(model, "n_features_in_", 0))
        if not expected or expected != model_features:
            raise ArtifactsUnavailable("LightGBM artifact feature schema does not match model feature ordering.")

    def _resolve_candidate_input(self, candidate_payload: dict) -> ResolutionResult:
        canonical = str(candidate_payload.get("canonicalName") or "")
        result = self.bridge.resolve_candidate(canonical)
        if result.status == "UNRESOLVED":
            ingredients = [str(item).strip() for item in candidate_payload.get("ingredients", []) if str(item).strip()]
            if len(ingredients) > 1:
                combo_result = self.bridge.resolve_candidate(" + ".join(ingredients))
                if combo_result.status != "UNRESOLVED":
                    return ResolutionResult(
                        input=canonical or result.input,
                        normalized=result.normalized,
                        resolved=combo_result.resolved,
                        status=combo_result.status,
                        tier=combo_result.tier,
                        candidates=combo_result.candidates,
                    )
        return result

    def inspect_coverage(self, request: dict) -> dict:
        candidate_res = self._resolve_candidate_input(request["candidateDrug"])
        indication_res = self.bridge.resolve_indication(request["indication"]["name"])
        raw_medications = request["patient"].get("currentMedications", [])
        med_results = [self.bridge.resolve_medication(value) for value in raw_medications]

        candidate = candidate_res.resolved if candidate_res.supported else candidate_res.normalized
        indication = indication_res.resolved if indication_res.supported else indication_res.normalized
        sex = normalize_sex(request["patient"].get("sex"))
        current = [res.resolved if res.supported else res.normalized for res in med_results]
        matrix, coverage = self.serious["featureBuilder"].transform_one({
            "age": request["patient"].get("age"),
            "sex": sex,
            "candidateDrug": candidate,
            "indication": indication,
            "currentMedications": current,
        })
        essential_inputs_known = coverage.sexKnown and coverage.candidateKnown and coverage.indicationKnown
        status = (
            "OUT_OF_VOCABULARY"
            if not essential_inputs_known
            else "DEGRADED_COVERAGE"
            if coverage.unknownCurrentMedications
            else "FULL"
        )
        return {
            "status": status,
            "inputCoverage": coverage.__dict__,
            "normalizedInput": {
                "sex": sex,
                "candidateDrug": candidate,
                "indication": indication,
                "currentMedications": current,
            },
            "terminologyResolution": {
                "candidateDrug": candidate_res.to_dict(),
                "indication": indication_res.to_dict(),
                "currentMedications": [res.to_dict() for res in med_results],
            },
            "matrix": matrix,
        }

    def inspect_terms(self, request: dict) -> dict:
        return {
            "status": "ok",
            "modelVersion": self.serious["versions"]["lightgbm"],
            "candidates": [
                self.bridge.resolve_candidate(value).to_dict()
                for value in request.get("candidates", [])
            ],
            "indications": [
                self.bridge.resolve_indication(value).to_dict()
                for value in request.get("indications", [])
            ],
            "medications": [
                self.bridge.resolve_medication(value).to_dict()
                for value in request.get("medications", [])
            ],
        }

    def predict(self, request: dict) -> dict:
        inspected = self.inspect_coverage(request)
        matrix = inspected.pop("matrix")
        coverage = inspected["inputCoverage"]
        resolution = inspected["terminologyResolution"]
        if int(matrix.shape[1]) != len(self.serious["featureBuilder"].feature_names):
            raise ArtifactsUnavailable("Generated LightGBM feature schema does not match the persisted schema.")
        if inspected["status"] == "OUT_OF_VOCABULARY":
            return {
                "status": "OUT_OF_VOCABULARY",
                "artifactMode": "FULL",
                "model": "LightGBM",
                "modelVersion": self.serious["versions"]["lightgbm"],
                "versions": self.serious["versions"],
                "inputCoverage": coverage,
                "normalizedInput": inspected["normalizedInput"],
                "terminologyResolution": resolution,
                "dataWindow": self.serious["dataWindow"],
                "generatedAt": datetime.now(timezone.utc).isoformat(),
                "message": "LightGBM did not score this request because one or more inputs are outside the protected training vocabulary. Correct the listed input or use a validated model that covers it.",
            }
        raw_probability = _lightgbm_probability(self.serious["model"], matrix)
        probability = float(self.serious["calibrator"].predict([raw_probability])[0])
        replica_probabilities = [
            float(replica["calibrator"].predict([_lightgbm_probability(replica["model"], matrix)])[0])
            for replica in self.bootstrap
        ]
        lower, upper = bootstrap_interval(np.asarray(replica_probabilities))
        labels = prediction_set(probability, float(self.serious["qHat"]))
        reliability, interpretation = _conformal_interpretation(labels)
        versions = self.serious["versions"]
        overall = {
            "task": "serious-outcome classification among FAERS adverse-event reports",
            "riskProbability": probability,
            "riskPercent": round(probability * 100, 2),
            "uncertainty": {
                "method": "bootstrap_model_variability",
                "level": 0.90,
                "lower": lower,
                "upper": upper,
                "replicas": len(self.bootstrap),
            },
            "adjustedRisk": upper,
            "conformal": {
                "method": "split_conformal_classification",
                "targetCoverage": 0.90,
                "qHat": float(self.serious["qHat"]),
                "predictionSet": labels,
                "setSize": len(labels),
                "reliability": reliability,
                "interpretation": interpretation,
                "calibrationVersion": versions["conformal"],
                "interval": None,
                "intervalNote": "Split-conformal classification produces a prediction set, not a probability confidence interval.",
            },
        }
        degraded_coverage = inspected["status"] == "DEGRADED_COVERAGE"
        return {
            "status": "DEGRADED_COVERAGE" if degraded_coverage else "ok",
            "artifactMode": "FULL",
            "model": "LightGBM",
            "modelVersion": versions["lightgbm"],
            "versions": {
                "preprocessing": versions["preprocessing"],
                "features": versions["features"],
                "lightgbm": versions["lightgbm"],
                "bootstrap": versions["bootstrap"],
                "conformal": versions["conformal"],
            },
            "overall": overall,
            "inputCoverage": coverage,
            "terminologyResolution": resolution,
            "dataWindow": self.serious["dataWindow"],
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "clinicalInterpretation": {
                "population": "FAERS adverse-event reporting context",
                "limitations": [
                    "FAERS is a spontaneous-reporting system and has reporting bias.",
                    "The risk probability is not exposed-population incidence.",
                    "Conformal output expresses classification-set reliability, not a conventional probability confidence interval.",
                ],
            },
            **({
                "message": "One or more active medicines are not represented in the LightGBM current-medication vocabulary. This is an exploratory estimate with incomplete medication coverage.",
            } if degraded_coverage else {}),
        }


# Retained as a stable import for the FastAPI app and downstream consumers.
Predictor = LightGBMPredictor
