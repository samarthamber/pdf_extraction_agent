"""
Pydantic models for the PDF Extraction Agent.
"""

from typing import List, Optional
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    uptime_seconds: float


class ExtractionFields(BaseModel):
    title: Optional[str] = None
    vendor: Optional[str] = None
    invoice_number: Optional[str] = None
    date: Optional[str] = None
    due_date: Optional[str] = None
    total: Optional[float] = None
    currency: Optional[str] = None
    reference_number: Optional[str] = None
    recipient: Optional[str] = None
    sender: Optional[str] = None


class InvokeResponse(BaseModel):
    request_id: str
    status: str
    is_valid: bool
    document_type: str
    page_count: int
    confidence_score: float
    extraction_warnings: List[str]
    fields: ExtractionFields
    suggested_action: str


class ManifestResponse(BaseModel):
    agent_name: str
    agent_id: str
    description: str
    protocol_type: str
    endpoint_url: str
    owner_domain: str
    capabilities: List[str]
    input_formats: List[str]
    output_formats: List[str]
    tags: List[str]
