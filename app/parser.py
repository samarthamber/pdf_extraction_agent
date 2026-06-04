"""
Field parser for the PDF Extraction Agent.

Pipeline:
1. Deterministic regex-based extraction of common fields.
2. Groq-assisted fallback for messy text (confidence < 0.6).
3. Document type detection from keyword heuristics.
4. Confidence scoring and warning generation.
"""

import json
import os
import re
from typing import Dict, Any, List, Tuple

from dotenv import load_dotenv

load_dotenv()

try:
    from groq import Groq
    _GROQ_AVAILABLE = True
except ImportError:
    _GROQ_AVAILABLE = False

from app.models import ExtractionFields

# ---------------------------------------------------------------------------
# Document type keywords
# ---------------------------------------------------------------------------
_DOC_TYPE_KEYWORDS: Dict[str, List[str]] = {
    "invoice": ["invoice", "bill", "billing", "inv-", "inv#", "amount due", "payment due"],
    "receipt": ["receipt", "transaction", "paid", "purchase", "order confirmation"],
    "contract": ["agreement", "contract", "terms and conditions", "parties", "whereas", "herein"],
    "report": ["report", "summary", "analysis", "findings", "executive summary"],
    "resume": ["resume", "curriculum vitae", "cv", "work experience", "education", "skills"],
    "letter": ["dear", "sincerely", "regards", "to whom it may concern", "yours faithfully"],
}

# ---------------------------------------------------------------------------
# Regex patterns
# ---------------------------------------------------------------------------
_INVOICE_NUMBER_RE = re.compile(
    r"(?:invoice|inv)[^\w]*[#:]?\s*([A-Z0-9\-]+)", re.IGNORECASE
)
_DATE_RE = re.compile(
    r"\b(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}|\d{4}[\/\-\.]\d{1,2}[\/\-\.]\d{1,2}|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4})\b",
    re.IGNORECASE,
)
_DUE_DATE_RE = re.compile(
    r"(?:due date|payment due)[^\d]*(\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}|\d{4}[\/\-\.]\d{1,2}[\/\-\.]\d{1,2})",
    re.IGNORECASE,
)
_TOTAL_RE = re.compile(
    r"(?:total|amount due|grand total|balance due)[^\d$€£]*[$€£]?\s*(\d[\d,]*\.?\d*)",
    re.IGNORECASE,
)
_CURRENCY_RE = re.compile(r"(USD|EUR|GBP|INR|CAD|AUD|\$|€|£)", re.IGNORECASE)
_VENDOR_RE = re.compile(
    r"(?:from|vendor|supplier|issued by|billed by|company)[:\s]+([A-Za-z0-9 &.,'-]+)",
    re.IGNORECASE,
)
_RECIPIENT_RE = re.compile(
    r"(?:to|bill to|ship to|client|customer)[:\s]+([A-Za-z0-9 &.,'-]+)",
    re.IGNORECASE,
)
_REF_RE = re.compile(
    r"(?:ref|reference|ref#|ref no)[^\w]*([A-Z0-9\-/]+)", re.IGNORECASE
)


# ---------------------------------------------------------------------------
# Deterministic extraction
# ---------------------------------------------------------------------------

def _try_match(pattern: re.Pattern, text: str) -> str | None:
    m = pattern.search(text)
    return m.group(1).strip() if m else None


def _deterministic_parse(text: str) -> Dict[str, Any]:
    """Run all regex patterns against the extracted text."""
    fields: Dict[str, Any] = {}

    if m := _INVOICE_NUMBER_RE.search(text):
        fields["invoice_number"] = m.group(1).strip()

    dates = _DATE_RE.findall(text)
    if dates:
        fields["date"] = dates[0]

    if m := _DUE_DATE_RE.search(text):
        fields["due_date"] = m.group(1).strip()

    if m := _TOTAL_RE.search(text):
        raw = m.group(1).replace(",", "")
        try:
            fields["total"] = float(raw)
        except ValueError:
            pass

    if m := _CURRENCY_RE.search(text):
        currency_map = {"$": "USD", "€": "EUR", "£": "GBP"}
        raw = m.group(1)
        fields["currency"] = currency_map.get(raw, raw.upper())

    if m := _VENDOR_RE.search(text):
        fields["vendor"] = m.group(1).strip()

    if m := _RECIPIENT_RE.search(text):
        fields["recipient"] = m.group(1).strip()

    if m := _REF_RE.search(text):
        fields["reference_number"] = m.group(1).strip()

    # Title: use the first non-empty line as a candidate title
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and len(stripped) > 3:
            fields["title"] = stripped[:120]
            break

    return fields


# ---------------------------------------------------------------------------
# Groq-assisted parsing
# ---------------------------------------------------------------------------

def _groq_parse(text: str) -> Dict[str, Any]:
    """Send extracted text to Groq and ask for structured JSON fields."""
    if not _GROQ_AVAILABLE:
        return {}

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return {}

    client = Groq(api_key=api_key)

    prompt = f"""You are a document field extractor. Given the following raw document text, extract the fields listed below and return ONLY a valid JSON object with those keys. If a field is not found, use null.

Fields to extract:
- title
- vendor
- invoice_number
- date (ISO format if possible)
- due_date (ISO format if possible)
- total (numeric)
- currency (3-letter code like USD, EUR, GBP)
- reference_number
- recipient
- sender

Document text:
\"\"\"
{text[:50000]}
\"\"\"

Return ONLY a JSON object, no explanation."""

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=512,
        )
        raw = response.choices[0].message.content.strip()

        # Strip markdown fences if present
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)

        return json.loads(raw)

    except Exception:
        return {}


# ---------------------------------------------------------------------------
# Document type detection
# ---------------------------------------------------------------------------

def _detect_document_type(text: str) -> str:
    lower = text.lower()
    scores: Dict[str, int] = {}
    for doc_type, keywords in _DOC_TYPE_KEYWORDS.items():
        scores[doc_type] = sum(1 for kw in keywords if kw in lower)

    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else "unknown"


# ---------------------------------------------------------------------------
# Confidence scoring
# ---------------------------------------------------------------------------

_SCORED_FIELDS = ["vendor", "date", "total", "invoice_number", "title", "recipient"]


def _score_confidence(fields: Dict[str, Any]) -> float:
    found = sum(1 for f in _SCORED_FIELDS if fields.get(f) is not None)
    return round(found / len(_SCORED_FIELDS), 2)


# ---------------------------------------------------------------------------
# Warning generation
# ---------------------------------------------------------------------------

def _build_warnings(
    fields: Dict[str, Any],
    raw_warnings: List[str],
    doc_type: str,
    confidence: float,
) -> List[str]:
    warnings = list(raw_warnings)

    if not fields.get("vendor"):
        warnings.append("missing_vendor")
    if not fields.get("total"):
        warnings.append("missing_total")
    if doc_type == "unknown":
        warnings.append("unclear_document_type")
    if confidence < 0.4:
        warnings.append("partial_extraction")

    # Deduplicate and cap at 3
    seen = []
    for w in warnings:
        if w not in seen:
            seen.append(w)
    return seen[:3]


# ---------------------------------------------------------------------------
# Suggested action
# ---------------------------------------------------------------------------

def _suggest_action(confidence: float, warnings: List[str], doc_type: str) -> str:
    if "low_text_coverage" in warnings or "partial_extraction" in warnings:
        return "Flag incomplete extraction"
    if "unclear_document_type" in warnings:
        return "Confirm document type"
    if confidence < 0.5:
        return "Request clarification"
    return "Send to downstream review"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_fields(
    text: str,
    raw_warnings: List[str],
) -> Tuple[ExtractionFields, str, float, List[str], str]:
    """
    Parse structured fields from raw extracted text.

    Returns:
        (fields, document_type, confidence_score, extraction_warnings, suggested_action)
    """
    # Step 1: deterministic
    field_dict = _deterministic_parse(text)
    confidence = _score_confidence(field_dict)

    # Step 2: Groq parsing if available to extract all details
    if _GROQ_AVAILABLE and os.getenv("GROQ_API_KEY") and len(text.strip()) > 10:
        groq_fields = _groq_parse(text)
        if groq_fields:
            for key, val in groq_fields.items():
                if val is not None and val != "":
                    field_dict[key] = val
            confidence = _score_confidence(field_dict)

    doc_type = _detect_document_type(text)
    warnings = _build_warnings(field_dict, raw_warnings, doc_type, confidence)
    action = _suggest_action(confidence, warnings, doc_type)

    # Safely convert total to float
    total_val = field_dict.get("total")
    if total_val is not None:
        try:
            total_val = float(str(total_val).replace(",", ""))
        except (ValueError, TypeError):
            total_val = None

    fields = ExtractionFields(
        title=field_dict.get("title"),
        vendor=field_dict.get("vendor"),
        invoice_number=field_dict.get("invoice_number"),
        date=str(field_dict["date"]) if field_dict.get("date") else None,
        due_date=str(field_dict["due_date"]) if field_dict.get("due_date") else None,
        total=total_val,
        currency=field_dict.get("currency"),
        reference_number=field_dict.get("reference_number"),
        recipient=field_dict.get("recipient"),
        sender=field_dict.get("sender"),
    )

    return fields, doc_type, confidence, warnings, action
