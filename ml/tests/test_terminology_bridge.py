import json

from vitanexus_ml.inference.hgnn_predictor import HgnnPredictor
from vitanexus_ml.inference.predictor import LightGBMPredictor
from vitanexus_ml.normalization import normalize_drug, normalize_indication
from vitanexus_ml.terminology import ClinicalTerminologyBridge


def test_training_normalization_parity_preserved():
    assert normalize_drug("Acetaminophen") == "PARACETAMOL"
    assert normalize_drug("Metformin Hydrochloride") == "METFORMIN HYDROCHLORIDE"
    assert normalize_indication("Type 2 diabetes mellitus") == "TYPE 2 DIABETES MELLITUS"


def test_drug_bridge_all_tiers_and_safety_guards(tmp_path):
    syn_file = tmp_path / "drug-synonyms.ndjson"
    syn_file.write_text(
        "\n".join([
            json.dumps({
                "structId": 1001,
                "genericDrug": "furosemide",
                "synonyms": [{"name": "frusemide", "preferred": True}],
            }),
            json.dumps({
                "structId": 1002,
                "genericDrug": "paroxetine",
                "synonyms": [{"name": "BRL-29060", "preferred": True}],
            }),
            # Deliberately ambiguous synonym across two distinct structIds -> must be excluded
            json.dumps({
                "structId": 1003,
                "genericDrug": "alpha",
                "synonyms": [{"name": "shared alias", "preferred": True}],
            }),
            json.dumps({
                "structId": 1004,
                "genericDrug": "beta",
                "synonyms": [{"name": "shared alias", "preferred": True}],
            }),
        ]),
        encoding="utf-8",
    )

    bridge = ClinicalTerminologyBridge(
        candidate_vocab={
            "METFORMIN",
            "ACETAMINOPHEN TRAMADOL",
            "ALBUTEROL",
            "SULFAMETHOXAZOLE",
            "AMOXICILLIN CLAVULANATE",
            "PAROXETINE",
            "DICLOFENAC SODIUM",
            "DICLOFENAC POTASSIUM",
        },
        medication_vocab={"METFORMIN", "PARACETAMOL", "ALBUTEROL", "PAROXETINE"},
        indication_vocab=set(),
        drug_synonyms_path=syn_file,
    )

    # L1 exact
    r1 = bridge.resolve_candidate("Metformin")
    assert r1.supported and r1.resolved == "METFORMIN" and r1.tier == "L1_EXACT"

    # L2 curated alias
    r2 = bridge.resolve_candidate("Salbutamol")
    assert r2.supported and r2.resolved == "ALBUTEROL" and r2.tier == "L2_CURATED_ALIAS"

    # L3 orthographic
    r3 = bridge.resolve_candidate("Sulphamethoxazole")
    assert r3.supported and r3.resolved == "SULFAMETHOXAZOLE" and r3.tier == "L3_ORTHOGRAPHIC"

    # L4 combination drug normalization (Paracetamol/Acetaminophen + Tramadol -> ACETAMINOPHEN TRAMADOL)
    r4 = bridge.resolve_candidate("Paracetamol/Acetaminophen + Tramadol")
    assert r4.supported and r4.resolved == "ACETAMINOPHEN TRAMADOL" and r4.tier == "L4_COMBO_CANONICAL"

    # L5 safe salt stripping when unambiguous
    r5 = bridge.resolve_candidate("Metformin Hydrochloride")
    assert r5.supported and r5.resolved == "METFORMIN" and r5.tier == "L5_SAFE_SALT_EQUIVALENCE"

    # Safety guard: route qualifier blocks systemic equivalence
    r_route = bridge.resolve_candidate("Metformin Ophthalmic")
    assert not r_route.supported and r_route.status == "UNRESOLVED"

    # Safety guard: distinct salt forms without parent in vocab must report AMBIGUOUS, not pick arbitrarily
    r_ambig = bridge.resolve_candidate("Diclofenac")
    assert not r_ambig.supported and r_ambig.status == "AMBIGUOUS"
    assert r_ambig.candidates == ("DICLOFENAC POTASSIUM", "DICLOFENAC SODIUM")

    # L6 unique DrugCentral synonym crosswalk
    r6 = bridge.resolve_candidate("BRL-29060")
    assert r6.supported and r6.resolved == "PAROXETINE" and r6.tier == "L6_VERIFIED_SYNONYM"

    # Ambiguous synonym across multiple structIds must not resolve falsely
    r_shared = bridge.resolve_candidate("shared alias")
    assert not r_shared.supported and r_shared.status == "UNRESOLVED"


def test_indication_bridge_all_tiers_and_ambiguity_guard(tmp_path):
    bridge = ClinicalTerminologyBridge(
        indication_vocab={
            "PAIN",
            "HYPERTENSION",
            "DIARRHOEA",
            "DIABETES MELLITUS TYPE 2",
            "LIVER ABSCESS",
            "THALASSAEMIA",
            "KIDNEY FAILURE",
        },
        drug_synonyms_path=tmp_path / "missing.ndjson",
    )

    assert bridge.resolve_indication("Pain").tier == "L1_EXACT"

    ind_alias = bridge.resolve_indication("Hypertensive disorder")
    assert ind_alias.supported and ind_alias.resolved == "HYPERTENSION" and ind_alias.tier == "L2_CURATED_ALIAS"

    ind_ortho = bridge.resolve_indication("Diarrhea")
    assert ind_ortho.supported and ind_ortho.resolved == "DIARRHOEA" and ind_ortho.tier == "L3_ORTHOGRAPHIC"

    ind_reorder = bridge.resolve_indication("Type 2 diabetes mellitus")
    assert ind_reorder.supported and ind_reorder.resolved == "DIABETES MELLITUS TYPE 2" and ind_reorder.tier == "L4_MEDDRA_TOKEN_REORDER"

    ind_prep = bridge.resolve_indication("Abscess of liver")
    assert ind_prep.supported and ind_prep.resolved == "LIVER ABSCESS" and ind_prep.tier == "L5_PREPOSITION_REORDER"

    ind_missing = bridge.resolve_indication("Diagnostic aid")
    assert not ind_missing.supported and ind_missing.status == "UNRESOLVED"


def test_lightgbm_and_hgnn_use_terminology_bridge_without_artifact_changes():
    lgbm = LightGBMPredictor()
    lgbm_result = lgbm.predict({
        "patient": {"age": 54, "sex": "F", "currentMedications": ["Metformin Hydrochloride"]},
        "candidateDrug": {"canonicalName": "Paracetamol/Acetaminophen + Tramadol", "ingredients": ["Paracetamol", "Tramadol"]},
        "indication": {"id": "htn", "name": "Hypertensive disorder", "source": "DrugCentral"},
    })
    assert lgbm_result["status"] == "ok"
    assert lgbm_result["inputCoverage"]["candidateKnown"] is True
    assert lgbm_result["inputCoverage"]["indicationKnown"] is True
    assert lgbm_result["inputCoverage"]["unknownCurrentMedications"] == []
    assert lgbm_result["terminologyResolution"]["candidateDrug"]["tier"] == "L4_COMBO_CANONICAL"
    assert lgbm_result["terminologyResolution"]["indication"]["tier"] == "L2_CURATED_ALIAS"

    hgnn = HgnnPredictor()
    frame, coverage, consumed = hgnn._prepare_input({
        "patient": {"age": 54, "sex": "F", "currentMedications": ["Metformin Hydrochloride"]},
        "candidateDrug": {"canonicalName": "Ibuprofen"},
        "indication": {"name": "Hypertensive disorder"},
    })
    assert coverage["status"] == "FULL"
    assert consumed["indication"] == "HYPERTENSION"
    assert frame["indication"].iloc[0] == "HYPERTENSION"
    assert hgnn.bridge.resolve_candidate("Metformin").status == "AMBIGUOUS"
