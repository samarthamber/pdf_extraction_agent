"""
Static manifest payload for the PDF Extraction Agent.
"""

MANIFEST = {
    "agent_name": "PDF Extraction Agent",
    "agent_id": "demo-pdf-extraction-agent",
    "description": (
        "Extracts structured fields from uploaded PDF and image documents "
        "using real text extraction and structured parsing."
    ),
    "protocol_type": "http",
    "endpoint_url": "http://localhost:8000/invoke",
    "owner_domain": "demo.local",
    "capabilities": [
        "pdf-text-extraction",
        "field-extraction",
        "document-structuring",
    ],
    "input_formats": ["pdf", "png", "jpg", "jpeg"],
    "output_formats": ["json"],
    "tags": ["pdf", "document", "extraction", "demo", "structured-data"],
}
