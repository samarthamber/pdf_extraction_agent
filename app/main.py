"""
PDF Extraction Agent — FastAPI application.

Endpoints:
    GET  /health    — service health + real uptime
    GET  /manifest  — agent metadata and capabilities
    POST /invoke    — upload PDF/image and receive structured extraction
"""

import os
import time
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.extractor import SUPPORTED_EXTENSIONS, get_extension, extract_text
from app.manifest import MANIFEST
from app.models import HealthResponse, InvokeResponse, ManifestResponse
from app.parser import parse_fields

# ---------------------------------------------------------------------------
# App initialisation
# ---------------------------------------------------------------------------

START_TIME = time.time()
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "10"))
MAX_FILE_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024

app = FastAPI(
    title="PDF Extraction Agent",
    description=(
        "Extracts structured fields from uploaded PDF and image documents "
        "using real text extraction and structured parsing."
    ),
    version="0.1.0",
)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health() -> HealthResponse:
    """Return service status and real uptime."""
    return HealthResponse(
        status="ok",
        service="pdf-extraction-agent",
        version="0.1.0",
        uptime_seconds=round(time.time() - START_TIME, 2),
    )


@app.get("/manifest", response_model=ManifestResponse, tags=["Metadata"])
async def manifest() -> ManifestResponse:
    """Return machine-readable agent metadata and capabilities."""
    return ManifestResponse(**MANIFEST)


@app.post("/invoke", response_model=InvokeResponse, tags=["Extraction"])
async def invoke(
    request_id: Annotated[str, Form(description="Unique request identifier")],
    file: Annotated[UploadFile, File(description="PDF, PNG, JPG, or JPEG document")],
) -> InvokeResponse:
    """
    Accept an uploaded PDF or image file and return structured extraction results.

    - **request_id**: caller-supplied identifier echoed in the response.
    - **file**: the document to process (pdf / png / jpg / jpeg).
    """
    # Validate file extension
    filename = file.filename or ""
    ext = get_extension(filename)

    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Unsupported file type: '{ext}'. "
                f"Accepted formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
            ),
        )

    # Validate file size if available from headers/metadata
    if file.size is not None and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum allowed size is {MAX_FILE_SIZE_MB}MB.",
        )

    # Read bytes
    file_bytes = await file.read()

    # Re-validate file size after reading to handle cases where file.size wasn't populated
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum allowed size is {MAX_FILE_SIZE_MB}MB.",
        )

    # Extract text
    text, page_count, extraction_warnings = extract_text(file_bytes, filename)

    # Parse structured fields
    fields, doc_type, confidence, warnings, action = parse_fields(
        text, extraction_warnings
    )

    return InvokeResponse(
        request_id=request_id,
        status="processed",
        is_valid=True,
        document_type=doc_type,
        page_count=page_count,
        confidence_score=confidence,
        extraction_warnings=warnings,
        fields=fields,
        suggested_action=action,
    )
