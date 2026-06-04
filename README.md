# PDF Extraction Agent

A standalone FastAPI-based document intelligence agent that accepts uploaded PDF and image files, extracts raw text, parses structured fields using deterministic rules and Groq-assisted parsing, and returns a clean JSON response.

---

## Why it is useful

Real-world document workflows require fast, reliable field extraction from invoices, contracts, receipts, and reports. This agent demonstrates how to build a production-style document processing service that is:

- Simple to deploy
- Easy to extend
- Immediately useful for demos or integrations

---

## Endpoint Table

| Method | Path        | Description                              |
|--------|-------------|------------------------------------------|
| GET    | `/health`   | Service status and real uptime           |
| GET    | `/manifest` | Agent metadata and capabilities          |
| POST   | `/invoke`   | Upload a document and extract fields     |
| GET    | `/docs`     | Interactive Swagger UI                   |

---

## Manifest Example

```json
{
  "agent_name": "PDF Extraction Agent",
  "agent_id": "demo-pdf-extraction-agent",
  "description": "Extracts structured fields from uploaded PDF and image documents using real text extraction and structured parsing.",
  "protocol_type": "http",
  "endpoint_url": "http://localhost:8000/invoke",
  "owner_domain": "demo.local",
  "capabilities": ["pdf-text-extraction", "field-extraction", "document-structuring"],
  "input_formats": ["pdf", "png", "jpg", "jpeg"],
  "output_formats": ["json"],
  "tags": ["pdf", "document", "extraction", "demo", "structured-data"]
}
```

---

## Upload Example Response

```json
{
  "request_id": "req_001",
  "status": "processed",
  "is_valid": true,
  "document_type": "invoice",
  "page_count": 2,
  "confidence_score": 0.83,
  "extraction_warnings": [],
  "fields": {
    "title": "Consulting Invoice",
    "vendor": "Beta Corp",
    "invoice_number": "INV-2001",
    "date": "2026-06-01",
    "due_date": null,
    "total": 1200.0,
    "currency": "USD",
    "reference_number": null,
    "recipient": "Acme Ltd",
    "sender": null
  },
  "suggested_action": "Send to downstream review"
}
```

---

## Field Explanations

| Field | Description |
|---|---|
| `document_type` | Detected category: `invoice`, `contract`, `receipt`, `report`, `resume`, `letter`, or `unknown` |
| `confidence_score` | `0.0–1.0` score based on how many key fields were successfully extracted |
| `extraction_warnings` | Up to 3 warnings such as `missing_vendor`, `low_text_coverage`, `unclear_document_type` |
| `suggested_action` | Recommended next step based on extraction quality |

---

## Local Run

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt

# Set your Groq API key
copy .env.example .env   # then edit .env with your key

uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/docs for the interactive Swagger UI.

---

## Docker Run

```bash
# Build
docker build -t pdf-extraction-agent .

# Run
docker run -p 8000:8000 --env-file .env pdf-extraction-agent
```

---

## Curl Example

```bash
curl -X POST "http://127.0.0.1:8000/invoke" \
  -F "request_id=req_001" \
  -F "file=@sample.pdf"
```

---

## Environment Variables

| Variable | Description |
|---|---|
| `GROQ_API_KEY` | Your Groq API key (used as fallback parser for messy documents) |

---

## Running Tests

```bash
pytest tests/test_invoke.py -v
```

---

## Project Structure

```
pdf_etraction_agent/
├── app/
│   ├── main.py        # FastAPI app + endpoints
│   ├── models.py      # Pydantic request/response models
│   ├── extractor.py   # PDF and image text extraction (PyMuPDF)
│   ├── parser.py      # Field parsing + Groq fallback
│   └── manifest.py    # Static manifest payload
├── tests/
│   └── test_invoke.py # Pytest test suite
├── requirements.txt
├── Dockerfile
└── README.md
```
