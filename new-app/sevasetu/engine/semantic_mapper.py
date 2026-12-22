"""Configurable Semantic Field-Mapping & Cross-Label Verification System.

Maps application-form labels and OCR-extracted document labels to canonical internal
field keys (e.g., 'Candidate Name' and 'Full Name' -> 'applicant_name'), while
preserving original labels and flagging ambiguous mappings as 'ambiguous' (Needs Review).
"""
import re
from dataclasses import dataclass

from sevasetu.models import FieldAlias


@dataclass
class MappingResult:
    original_label: str
    canonical_key: str | None
    status: str  # mapped | ambiguous | unmapped
    confidence: str  # confirmed | ambiguous | none
    alias_version: int
    notes: str = ""


def normalize_label(label: str) -> str:
    if not label:
        return ""
    cleaned = label.lower().strip()
    cleaned = re.sub(r"['’`]", "", cleaned)
    cleaned = re.sub(r"[^a-z0-9/\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


class SemanticFieldMapper:
    """Loads active aliases from DB and resolves labels with context scoping."""

    def __init__(self, service_id: int | None = None, doc_type: str | None = None):
        self.service_id = service_id
        self.doc_type = doc_type
        self.alias_version = 1
        self._lookup: dict[str, tuple[str, str, int, str]] = {}
        self._load()

    def _load(self) -> None:
        aliases = FieldAlias.query.filter_by(is_active=True).all()
        max_ver = 1
        # Apply global aliases first, then service-specific, then doc-specific overrides
        def specificity(a: FieldAlias) -> int:
            score = 0
            if a.service_id is not None:
                score += 1
            if a.doc_type:
                score += 2
            return score

        for a in sorted(aliases, key=specificity):
            if a.service_id is not None and a.service_id != self.service_id:
                continue
            if a.doc_type and self.doc_type and a.doc_type != self.doc_type:
                continue
            if a.doc_type and not self.doc_type:
                continue
            norm = normalize_label(a.alias_label)
            self._lookup[norm] = (a.canonical_key, a.confidence, a.alias_version, a.notes or "")
            if a.alias_version > max_ver:
                max_ver = a.alias_version
        self.alias_version = max_ver

    def resolve(self, label: str) -> MappingResult:
        norm = normalize_label(label)
        if not norm:
            return MappingResult(label, None, "unmapped", "none", self.alias_version)

        # Direct normalized match
        if norm in self._lookup:
            ck, conf, ver, notes = self._lookup[norm]
            status = "ambiguous" if conf == "ambiguous" else "mapped"
            return MappingResult(label, ck, status, conf, ver, notes)

        # Fallback: remove common suffixes like 'of applicant' handled by lookup; check exact canonical match
        snake = norm.replace(" ", "_")
        canonical_keys = {v[0] for v in self._lookup.values()}
        if snake in canonical_keys:
            return MappingResult(label, snake, "mapped", "confirmed", self.alias_version, "Exact canonical key match")

        return MappingResult(label, None, "unmapped", "none", self.alias_version, "No semantic mapping configured")
