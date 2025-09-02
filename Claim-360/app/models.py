"""
Pydantic models for healthcare data structures
"""
from __future__ import annotations
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from enum import Enum

class PayerRow(BaseModel):
    """Payer directory information model"""
    payer_id: str = Field(..., description="Unique payer identifier")
    name: str = Field(..., description="Payer name")
    lob: str = Field(..., description="Line of business")
    phone: Optional[str] = Field(None, description="Contact phone number")
    fax: Optional[str] = Field(None, description="Fax number")
    appeals_fax: Optional[str] = Field(None, description="Appeals fax number")
    mailing_address: Optional[str] = Field(None, description="Mailing address")
    appeals_address: Optional[str] = Field(None, description="Appeals address")
    portal_url: Optional[str] = Field(None, description="Provider portal URL")
    tfl_initial: Optional[int] = Field(None, description="Timely filing limit - initial (days)")
    tfl_corrected: Optional[int] = Field(None, description="Timely filing limit - corrected claims (days)")
    tfl_appeal: Optional[int] = Field(None, description="Timely filing limit - appeals (days)")
    source_url: Optional[str] = Field(None, description="Source URL for information")

class EraAnalysisRequest(BaseModel):
    """Request model for ERA analysis"""
    text_835: str = Field(..., description="Raw 835 EDI text content")
    payer_id: Optional[str] = Field(None, description="Optional payer identifier")

class PolicyIngestionRequest(BaseModel):
    """Request model for policy document ingestion"""
    payer_id: str = Field(..., description="Payer identifier")
    lob: str = Field("", description="Line of business")
    text: str = Field(..., description="Policy document text content")
    citation: str = Field("", description="Citation or reference")

class RemarkType(str, Enum):
    """Types of remark codes"""
    CARC = "CARC"  # Claim Adjustment Reason Code
    RARC = "RARC"  # Remittance Advice Remark Code

class Remark(BaseModel):
    """Remark code model for denials and adjustments"""
    code: str = Field(..., description="Remark code")
    type: RemarkType = Field(..., description="Type of remark (CARC/RARC)")

class ServiceLine(BaseModel):
    """Service line model for ERA claims"""
    cpt: str = Field(..., description="CPT/HCPCS code")
    modifiers: List[str] = Field(default_factory=list, description="Procedure modifiers")
    units: float = Field(1.0, description="Units of service")
    charge: float = Field(0.0, description="Charged amount")
    paid: float = Field(0.0, description="Paid amount")
    denials: List[Remark] = Field(default_factory=list, description="Denial/adjustment codes")

class Claim(BaseModel):
    """Claim model for ERA processing"""
    claim_id: str = Field(..., description="Claim identifier")
    total_charge: float = Field(0.0, description="Total charged amount")
    total_paid: float = Field(0.0, description="Total paid amount")
    lines: List[ServiceLine] = Field(default_factory=list, description="Service lines")

class FindingSeverity(str, Enum):
    """Severity levels for compliance findings"""
    INFO = "INFO"
    WARN = "WARN"
    FAIL = "FAIL"

class Finding(BaseModel):
    """Compliance finding model"""
    code: str = Field(..., description="Finding type code (MUE, NCCI, CARC, etc.)")
    severity: FindingSeverity = Field(..., description="Severity level")
    message: str = Field(..., description="Finding description")
    recommendation: Optional[str] = Field(None, description="Recommended action")

class CodeFacts(BaseModel):
    """Medical code facts and information"""
    code: str = Field(..., description="Medical code")
    descriptor: Dict[str, str] = Field(..., description="Code descriptors")
    mue: Optional[Dict[str, int]] = Field(None, description="MUE information")
    ncci_pairs: List[str] = Field(default_factory=list, description="Related NCCI codes")

class EraAnalysisResult(BaseModel):
    """Result model for ERA analysis"""
    claim: Claim = Field(..., description="Processed claim data")
    findings: Dict[str, List[Finding]] = Field(..., description="Compliance findings per service line")
    comment: str = Field(..., description="Analysis summary comment")

class AnalysisResponse(BaseModel):
    """Response model for ERA analysis endpoint"""
    ok: bool = Field(True, description="Success indicator")
    results: List[EraAnalysisResult] = Field(..., description="Analysis results")

class IngestionResponse(BaseModel):
    """Response model for data ingestion endpoints"""
    ok: bool = Field(True, description="Success indicator")
    message: str = Field("", description="Status message")
    count: Optional[int] = Field(None, description="Number of records processed")

class MUEInfo(BaseModel):
    """MUE (Medically Unlikely Edits) information"""
    value: int = Field(..., description="Maximum allowable units")
    ai: int = Field(..., description="Adjudication indicator")
