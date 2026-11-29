from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Iterable

from vitanexus_ml.config import PROJECT_ROOT
from vitanexus_ml.normalization import normalize_drug, normalize_indication, normalize_text


DEFAULT_DRUG_SYNONYMS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "drugcentral" / "drug-synonyms.ndjson"
)

_DRUG_ALIASES: dict[str, tuple[str, ...]] = {
    "PARACETAMOL": ("ACETAMINOPHEN",),
    "ACETAMINOPHEN": ("PARACETAMOL",),
    "BECLOMETASONE": ("BECLOMETHASONE",),
    "BECLOMETHASONE": ("BECLOMETASONE",),
    "LIGNOCAINE": ("LIDOCAINE",),
    "LIDOCAINE": ("LIGNOCAINE",),
    "FRUSEMIDE": ("FUROSEMIDE",),
    "FUROSEMIDE": ("FRUSEMIDE",),
    "SALBUTAMOL": ("ALBUTEROL",),
    "ALBUTEROL": ("SALBUTAMOL",),
    "CICLOSPORIN": ("CYCLOSPORINE",),
    "CYCLOSPORINE": ("CICLOSPORIN",),
    "ADRENALINE": ("EPINEPHRINE",),
    "EPINEPHRINE": ("ADRENALINE",),
    "NORADRENALINE": ("NOREPINEPHRINE",),
    "NOREPINEPHRINE": ("NORADRENALINE",),
    "PETHIDINE": ("MEPERIDINE",),
    "MEPERIDINE": ("PETHIDINE",),
    "CHLORPHENAMINE": ("CHLORPHENIRAMINE",),
    "CHLORPHENIRAMINE": ("CHLORPHENAMINE",),
    "CHLORTALIDONE": ("CHLORTHALIDONE",),
    "CHLORTHALIDONE": ("CHLORTALIDONE",),
    "CLOMIFENE": ("CLOMIPHENE",),
    "CLOMIPHENE": ("CLOMIFENE",),
    "ASPIRIN": ("ACETYLSALICYLIC ACID",),
    "ACETYLSALICYLIC ACID": ("ASPIRIN",),
    "RIBOFLAVINE": ("RIBOFLAVIN",),
    "RIBOFLAVIN": ("RIBOFLAVINE",),
}

_INDICATION_ALIASES: dict[str, tuple[str, ...]] = {
    "CHRONIC IRON OVERLOAD": ("IRON OVERLOAD",),
    "TRANSFUSIONAL IRON OVERLOAD": ("IRON OVERLOAD",),
    "THALASSEMIA": ("THALASSAEMIA",),
    "BETA THALASSEMIA": ("THALASSAEMIA BETA",),
    "HYPERTENSIVE DISORDER": ("HYPERTENSION",),
    "BENIGN ESSENTIAL HYPERTENSION": ("ESSENTIAL HYPERTENSION",),
    "DIABETES": ("DIABETES MELLITUS",),
    "TYPE 2 DIABETES MELLITUS": ("TYPE 2 DIABETES MELLITUS", "DIABETES MELLITUS NON-INSULIN-DEPENDENT"),
    "TYPE 1 DIABETES MELLITUS": ("TYPE 1 DIABETES MELLITUS", "INSULIN-DEPENDENT DIABETES MELLITUS"),
}

_INDICATION_ORTHO_PAIRS: tuple[tuple[str, str], ...] = (
    ("DIARRHEA", "DIARRHOEA"),
    ("EDEMA", "OEDEMA"),
    ("ANEMIA", "ANAEMIA"),
    ("ESOPHAG", "OESOPHAG"),
    ("LEUKEMIA", "LEUKAEMIA"),
    ("HEMORRH", "HAEMORRH"),
    ("FETAL", "FOETAL"),
    ("GYNEC", "GYNAEC"),
    ("PEDIAT", "PAEDIAT"),
    ("CELIAC", "COELIAC"),
    ("THALASSEMIA", "THALASSAEMIA"),
    ("ISCHEM", "ISCHAEM"),
    ("DYSPNEA", "DYSPNOEA"),
    ("APNEA", "APNOEA"),
    ("AMENORRHEA", "AMENORRHOEA"),
)

_DRUG_ORTHO_PAIRS: tuple[tuple[str, str], ...] = (
    ("PH", "F"),
    ("SULPH", "SULF"),
    ("AE", "E"),
    ("OE", "E"),
    ("METASONE", "METHASONE"),
    ("XYCILLIN", "XICILLIN"),
)

_SYSTEMIC_SALTS: frozenset[str] = frozenset({
    "HYDROCHLORIDE", "HCL", "DIHYDROCHLORIDE", "SODIUM", "POTASSIUM",
    "CALCIUM", "MAGNESIUM", "SULFATE", "SULPHATE", "TARTRATE", "BITARTRATE",
    "MALEATE", "FUMARATE", "SUCCINATE", "PHOSPHATE", "ACETATE", "CITRATE",
    "MESYLATE", "BESYLATE", "BROMIDE", "CHLORIDE", "HYDROBROMIDE", "NITRATE",
    "OXALATE", "PROPIONATE", "VALERATE", "TOSYLATE", "PAMOATE", "GLUCONATE",
    "LACTATE", "MONOHYDRATE", "DIHYDRATE", "ANHYDROUS", "TROMETHAMINE",
    "DISODIUM", "DIPROPIONATE", "FUROATE", "ACETONIDE", "BENZOATE",
})

_ROUTE_QUALIFIERS: frozenset[str] = frozenset({
    "TOPICAL", "OPHTHALMIC", "NASAL", "OTIC", "VAGINAL", "INHALATION",
    "TRANSDERMAL", "RECTAL", "INTRADERMAL", "SUBCUTANEOUS", "INTRAVENOUS",
})

_PREPOSITION_STOPWORDS: frozenset[str] = frozenset({"OF", "THE", "AND", "IN", "TO"})


@dataclass(frozen=True)
class ResolutionResult:
    input: str
    normalized: str
    resolved: str | None
    status: str  # RESOLVED | UNRESOLVED | AMBIGUOUS
    tier: str
    candidates: tuple[str, ...] = ()

    @property
    def supported(self) -> bool:
        return self.status == "RESOLVED" and self.resolved is not None

    def to_dict(self) -> dict:
        return {
            "input": self.input,
            "normalized": self.normalized,
            "resolved": self.resolved,
            "status": self.status,
            "tier": self.tier,
            "supported": self.supported,
            "candidates": list(self.candidates),
        }


def _strip_systemic_salts(normalized: str) -> str:
    tokens = [token for token in normalized.split() if token not in _SYSTEMIC_SALTS]
    return " ".join(tokens)


def _has_route_qualifier(normalized: str) -> bool:
    return any(token in _ROUTE_QUALIFIERS for token in normalized.split())


def _drug_ortho_variants(term: str) -> set[str]:
    variants = {term}
    for left, right in _DRUG_ORTHO_PAIRS:
        current = list(variants)
        for item in current:
            if left in item:
                variants.add(item.replace(left, right))
            if right in item:
                variants.add(item.replace(right, left))
    variants.discard(term)
    return variants


def _indication_ortho_variants(term: str) -> set[str]:
    variants: set[str] = set()
    for left, right in _INDICATION_ORTHO_PAIRS:
        if left in term:
            variants.add(term.replace(left, right))
        if right in term:
            variants.add(term.replace(right, left))
    variants.discard(term)
    return variants


def _combo_token_signatures(raw_term: str) -> list[tuple[str, ...]]:
    parts = [normalize_text(part) for part in re.split(r"[+/]", raw_term or "") if part.strip()]
    if len(parts) <= 1:
        return []
    # Deduplicate synonymous names inside strings like "Paracetamol/Acetaminophen + Tramadol".
    canonical_parts: list[str] = []
    seen_groups: set[str] = set()
    for part in parts:
        group_key = "PARACETAMOL" if part in {"PARACETAMOL", "ACETAMINOPHEN"} else part
        if group_key not in seen_groups:
            seen_groups.add(group_key)
            canonical_parts.append(part)
    if len(canonical_parts) <= 1:
        return []
    # FAERS combination vocabularies keep ACETAMINOPHEN space-separated while single drugs use PARACETAMOL.
    acetaminophen_form = tuple(sorted("ACETAMINOPHEN" if p in {"PARACETAMOL", "ACETAMINOPHEN"} else p for p in canonical_parts))
    paracetamol_form = tuple(sorted("PARACETAMOL" if p in {"PARACETAMOL", "ACETAMINOPHEN"} else p for p in canonical_parts))
    signatures = [acetaminophen_form]
    if paracetamol_form != acetaminophen_form:
        signatures.append(paracetamol_form)
    # Also try salt-stripped component forms.
    stripped_ace = tuple(sorted(_strip_systemic_salts(p) for p in acetaminophen_form if _strip_systemic_salts(p)))
    if stripped_ace and stripped_ace not in signatures:
        signatures.append(stripped_ace)
    return signatures


def _load_drugcentral_synonyms(path: Path) -> dict[str, tuple[str, ...]]:
    if not path.exists():
        return {}
    name_to_structs: dict[str, set[str]] = defaultdict(set)
    struct_terms: dict[str, set[str]] = defaultdict(set)
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            sid = str(record.get("structId") or "")
            canonical = normalize_text(record.get("genericDrug") or "")
            if not sid or not canonical:
                continue
            name_to_structs[canonical].add(sid)
            struct_terms[sid].add(canonical)
            for syn in record.get("synonyms") or []:
                syn_norm = normalize_text(syn.get("name") or "")
                if not syn_norm or len(syn_norm) < 3:
                    continue
                # Restrict to preferred or clean single/two-word INN/USAN names to avoid mixture noise.
                if syn.get("preferred") or len(syn_norm.split()) <= 3:
                    name_to_structs[syn_norm].add(sid)
                    struct_terms[sid].add(syn_norm)
    crosswalk: dict[str, tuple[str, ...]] = {}
    for term, sids in name_to_structs.items():
        if len(sids) == 1:
            sid = next(iter(sids))
            crosswalk[term] = tuple(sorted(struct_terms[sid]))
    return crosswalk


class _VocabIndex:
    def __init__(self, terms: Iterable[str], *, drug_mode: bool):
        self.vocab = frozenset(t for t in terms if t and t != "UNKNOWN")
        self.by_sorted_tokens: dict[str, list[str]] = defaultdict(list)
        self.by_base_salt: dict[str, list[str]] = defaultdict(list)
        self.by_no_stop_tokens: dict[str, list[str]] = defaultdict(list)
        for item in sorted(self.vocab):
            self.by_sorted_tokens[" ".join(sorted(item.split()))].append(item)
            if drug_mode:
                if not _has_route_qualifier(item):
                    stripped = _strip_systemic_salts(item)
                    if stripped:
                        self.by_base_salt[stripped].append(item)
            else:
                no_stop = " ".join(sorted(w for w in item.split() if w not in _PREPOSITION_STOPWORDS))
                if no_stop:
                    self.by_no_stop_tokens[no_stop].append(item)


class ClinicalTerminologyBridge:
    """Provenance-aware pre-inference bridge onto frozen ML vocabularies."""

    def __init__(
        self,
        *,
        candidate_vocab: Iterable[str] = (),
        medication_vocab: Iterable[str] = (),
        indication_vocab: Iterable[str] = (),
        drug_synonyms_path: Path | None = DEFAULT_DRUG_SYNONYMS_PATH,
    ):
        self._candidate_index = _VocabIndex(candidate_vocab, drug_mode=True)
        self._medication_index = _VocabIndex(medication_vocab, drug_mode=True)
        self._indication_index = _VocabIndex(indication_vocab, drug_mode=False)
        self._dc_synonyms = _load_drugcentral_synonyms(drug_synonyms_path) if drug_synonyms_path else {}

    def resolve_candidate(self, value: str) -> ResolutionResult:
        return self._resolve_drug(value, self._candidate_index)

    def resolve_medication(self, value: str) -> ResolutionResult:
        return self._resolve_drug(value, self._medication_index)

    def resolve_indication(self, value: str) -> ResolutionResult:
        raw = str(value or "")
        normalized = normalize_indication(raw)
        if not normalized or normalized == "UNKNOWN":
            return ResolutionResult(raw, normalized or "UNKNOWN", None, "UNRESOLVED", "L7_UNRESOLVED")
        index = self._indication_index

        # L1 Exact
        if normalized in index.vocab:
            return ResolutionResult(raw, normalized, normalized, "RESOLVED", "L1_EXACT", (normalized,))

        # L2 Curated aliases
        alias_hits = tuple(dict.fromkeys(alt for alt in _INDICATION_ALIASES.get(normalized, ()) if alt in index.vocab))
        if len(alias_hits) == 1:
            return ResolutionResult(raw, normalized, alias_hits[0], "RESOLVED", "L2_CURATED_ALIAS", alias_hits)
        if len(alias_hits) > 1:
            return ResolutionResult(raw, normalized, None, "AMBIGUOUS", "L7_AMBIGUOUS", alias_hits)

        # L3 Orthographic variants
        ortho_candidates = _indication_ortho_variants(normalized)
        ortho_hits = tuple(sorted(cand for cand in ortho_candidates if cand in index.vocab))
        if len(ortho_hits) == 1:
            return ResolutionResult(raw, normalized, ortho_hits[0], "RESOLVED", "L3_ORTHOGRAPHIC", ortho_hits)
        if len(ortho_hits) > 1:
            return ResolutionResult(raw, normalized, None, "AMBIGUOUS", "L7_AMBIGUOUS", ortho_hits)

        # L4 MedDRA token-set reordering (over normalized + ortho forms)
        reorder_hits: set[str] = set()
        for form in {normalized, *ortho_candidates}:
            key = " ".join(sorted(form.split()))
            reorder_hits.update(index.by_sorted_tokens.get(key, ()))
        if len(reorder_hits) == 1:
            hit = next(iter(reorder_hits))
            return ResolutionResult(raw, normalized, hit, "RESOLVED", "L4_MEDDRA_TOKEN_REORDER", (hit,))
        if len(reorder_hits) > 1:
            return ResolutionResult(raw, normalized, None, "AMBIGUOUS", "L7_AMBIGUOUS", tuple(sorted(reorder_hits)))

        # L5 Preposition/stopword reordering ("ABSCESS OF LIVER" -> "LIVER ABSCESS")
        stop_hits: set[str] = set()
        for form in {normalized, *ortho_candidates}:
            key = " ".join(sorted(w for w in form.split() if w not in _PREPOSITION_STOPWORDS))
            if key:
                stop_hits.update(index.by_no_stop_tokens.get(key, ()))
        if len(stop_hits) == 1:
            hit = next(iter(stop_hits))
            return ResolutionResult(raw, normalized, hit, "RESOLVED", "L5_PREPOSITION_REORDER", (hit,))
        if len(stop_hits) > 1:
            return ResolutionResult(raw, normalized, None, "AMBIGUOUS", "L7_AMBIGUOUS", tuple(sorted(stop_hits)))

        # L6 Curated concept-level synonyms after ortho/reorder (none ambiguous)
        for form in ortho_candidates:
            hits = tuple(dict.fromkeys(alt for alt in _INDICATION_ALIASES.get(form, ()) if alt in index.vocab))
            if len(hits) == 1:
                return ResolutionResult(raw, normalized, hits[0], "RESOLVED", "L6_VERIFIED_SYNONYM", hits)

        return ResolutionResult(raw, normalized, None, "UNRESOLVED", "L7_UNRESOLVED")

    def _resolve_drug(self, value: str, index: _VocabIndex) -> ResolutionResult:
        raw = str(value or "")
        normalized = normalize_drug(raw)
        if not normalized or normalized == "UNKNOWN":
            return ResolutionResult(raw, normalized or "UNKNOWN", None, "UNRESOLVED", "L7_UNRESOLVED")

        # L1 Exact
        if normalized in index.vocab:
            return ResolutionResult(raw, normalized, normalized, "RESOLVED", "L1_EXACT", (normalized,))

        # L2 Curated aliases
        alias_hits = tuple(dict.fromkeys(alt for alt in _DRUG_ALIASES.get(normalized, ()) if alt in index.vocab))
        if len(alias_hits) == 1:
            return ResolutionResult(raw, normalized, alias_hits[0], "RESOLVED", "L2_CURATED_ALIAS", alias_hits)
        if len(alias_hits) > 1:
            return ResolutionResult(raw, normalized, None, "AMBIGUOUS", "L7_AMBIGUOUS", alias_hits)

        # L3 Orthographic variants
        ortho_candidates = _drug_ortho_variants(normalized)
        ortho_hits = tuple(sorted(cand for cand in ortho_candidates if cand in index.vocab))
        if len(ortho_hits) == 1:
            return ResolutionResult(raw, normalized, ortho_hits[0], "RESOLVED", "L3_ORTHOGRAPHIC", ortho_hits)
        if len(ortho_hits) > 1:
            return ResolutionResult(raw, normalized, None, "AMBIGUOUS", "L7_AMBIGUOUS", ortho_hits)

        # L4 Combination canonicalization (+ / splitting, PARACETAMOL<->ACETAMINOPHEN in combos, token-order match)
        combo_hits: set[str] = set()
        for sig in _combo_token_signatures(raw):
            joined = " ".join(sig)
            if joined in index.vocab:
                combo_hits.add(joined)
            combo_hits.update(index.by_sorted_tokens.get(joined, ()))
        if len(combo_hits) == 1:
            hit = next(iter(combo_hits))
            return ResolutionResult(raw, normalized, hit, "RESOLVED", "L4_COMBO_CANONICAL", (hit,))
        if len(combo_hits) > 1:
            return ResolutionResult(raw, normalized, None, "AMBIGUOUS", "L7_AMBIGUOUS", tuple(sorted(combo_hits)))

        # L5 Safe systemic salt-form equivalence (never crosses route qualifiers or conflates multiple distinct salts)
        if not _has_route_qualifier(normalized):
            base = _strip_systemic_salts(normalized)
            salt_candidates: set[str] = set()
            for candidate_base in {base, *_drug_ortho_variants(base), *(_DRUG_ALIASES.get(base, ()))}:
                if not candidate_base:
                    continue
                if candidate_base in index.vocab:
                    salt_candidates.add(candidate_base)
                salt_candidates.update(index.by_base_salt.get(candidate_base, ()))
            if len(salt_candidates) == 1:
                hit = next(iter(salt_candidates))
                return ResolutionResult(raw, normalized, hit, "RESOLVED", "L5_SAFE_SALT_EQUIVALENCE", (hit,))
            if len(salt_candidates) > 1:
                # Prefer exact parent molecule if it exists in vocab among salt matches.
                if base in salt_candidates:
                    return ResolutionResult(raw, normalized, base, "RESOLVED", "L5_SAFE_SALT_EQUIVALENCE", (base,))
                return ResolutionResult(raw, normalized, None, "AMBIGUOUS", "L7_AMBIGUOUS", tuple(sorted(salt_candidates)))

        # L6 Unambiguous DrugCentral synonym crosswalk (unique struct_id only)
        text_key = normalize_text(raw)
        base_key = _strip_systemic_salts(text_key)
        dc_alts: set[str] = set()
        for lookup_key in (text_key, normalized, base_key):
            if not lookup_key:
                continue
            for alt in self._dc_synonyms.get(lookup_key, ()):
                dc_alts.add(alt)
        dc_hits: set[str] = set()
        for alt in dc_alts:
            alt_norm = normalize_drug(alt)
            if alt_norm in index.vocab:
                dc_hits.add(alt_norm)
            elif not _has_route_qualifier(alt_norm):
                alt_base = _strip_systemic_salts(alt_norm)
                if alt_base in index.vocab:
                    dc_hits.add(alt_base)
                else:
                    dc_hits.update(index.by_base_salt.get(alt_base, ()))
        if len(dc_hits) == 1:
            hit = next(iter(dc_hits))
            return ResolutionResult(raw, normalized, hit, "RESOLVED", "L6_VERIFIED_SYNONYM", (hit,))
        if len(dc_hits) > 1:
            return ResolutionResult(raw, normalized, None, "AMBIGUOUS", "L7_AMBIGUOUS", tuple(sorted(dc_hits)))

        return ResolutionResult(raw, normalized, None, "UNRESOLVED", "L7_UNRESOLVED")
