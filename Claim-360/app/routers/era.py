"""
ERA Analysis Router
Handles Electronic Remittance Advice analysis with NCCI/MUE validation
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import List
from app.models import EraAnalysisRequest, AnalysisResponse, EraAnalysisResult
from app.services.era_parser import parse_835_edi, validate_edi_format
from app.services.rules_engine import evaluate_service_line, generate_analysis_comment

router = APIRouter()

@router.post("/era", response_model=AnalysisResponse)
async def analyze_era(request: EraAnalysisRequest):
    """
    Analyze 835 ERA file for NCCI/MUE compliance and denial code interpretation
    
    This endpoint processes Electronic Remittance Advice (ERA) files and provides:
    - NCCI (National Correct Coding Initiative) compliance checking
    - MUE (Medically Unlikely Edits) validation
    - CARC/RARC denial code interpretation
    - Actionable recommendations for resubmission or appeals
    
    Args:
        request: ERA analysis request containing 835 EDI text and optional payer ID
        
    Returns:
        Analysis results with findings and recommendations per claim
        
    Raises:
        HTTPException: If EDI format is invalid or processing fails
    """
    try:
        # Validate basic EDI format
        if not validate_edi_format(request.text_835):
            raise HTTPException(
                status_code=400,
                detail="Invalid 835 EDI format. Please provide valid EDI text with proper segments and terminators."
            )
        
        # Parse 835 EDI text to extract claims
        claims = parse_835_edi(request.text_835)
        
        if not claims:
            raise HTTPException(
                status_code=400,
                detail="No claims found in EDI text. Please verify the EDI content contains valid CLP segments."
            )
        
        results: List[EraAnalysisResult] = []
        
        for claim in claims:
            findings_per_line = {}
            
            # Get all codes in this claim for NCCI cross-checking
            all_codes = [line.cpt for line in claim.lines if line.cpt]
            
            # Evaluate each service line
            for line_index, service_line in enumerate(claim.lines, 1):
                if not service_line.cpt:
                    continue
                
                # Get codes from other lines for NCCI validation
                sibling_codes = [code for code in all_codes if code != service_line.cpt]
                
                # Perform comprehensive compliance evaluation
                findings = evaluate_service_line(service_line, sibling_codes)
                findings_per_line[line_index] = findings
            
            # Generate analysis comment with recommendations
            comment = generate_analysis_comment(findings_per_line, request.payer_id)
            
            # Create analysis result
            result = EraAnalysisResult(
                claim=claim,
                findings={str(k): [finding.dict() for finding in v] for k, v in findings_per_line.items()},
                comment=comment
            )
            
            results.append(result)
        
        return AnalysisResponse(ok=True, results=results)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing ERA: {str(e)}"
        )

@router.get("/era/sample")
async def get_sample_era():
    """
    Get a sample 835 EDI format for testing purposes
    
    Returns:
        Sample 835 EDI text structure
    """
    sample_edi = """ISA*00*          *00*          *ZZ*PAYER001       *ZZ*PROVIDER001    *240823*1430*U*00401*000000001*0*T*:~
GS*HP*PAYER001*PROVIDER001*20240823*1430*1*X*004010X091A1~
ST*835*0001~
BPR*I*150.00*C*ACH*CTX*01*123456789*DA*987654321*1234567890**01*123456789*DA*987654321*20240823~
TRN*1*1234567890*1234567890~
N1*PR*SAMPLE PAYER~
N3*123 PAYER STREET~
N4*PAYER CITY*ST*12345~
CLP*CLM001*1*200.00*150.00**MC*1234567890123456*11~
SVC*HC:99213:*75.00*65.00**1~
CAS*CO*97*10.00*1~
SVC*HC:36415:*125.00*85.00**1~
SE*12*0001~
GE*1*1~
IEA*1*000000001~"""
    
    return {
        "sample_edi": sample_edi,
        "description": "Sample 835 EDI with CLP (claim) and SVC (service) segments",
        "usage": "POST this text_835 content to /analyze/era endpoint for analysis"
    }

@router.get("/era/help")
async def get_era_help():
    """
    Get help information for ERA analysis features
    
    Returns:
        Documentation for ERA analysis capabilities
    """
    return {
        "endpoint": "/analyze/era",
        "method": "POST",
        "description": "Analyze 835 Electronic Remittance Advice files",
        "capabilities": [
            "Parse 835 EDI format claims and service lines",
            "Validate MUE (Medically Unlikely Edits) compliance", 
            "Check NCCI (National Correct Coding Initiative) rules",
            "Interpret CARC (Claim Adjustment Reason Codes)",
            "Interpret RARC (Remittance Advice Remark Codes)",
            "Generate actionable recommendations"
        ],
        "input_format": {
            "text_835": "Raw 835 EDI text content",
            "payer_id": "Optional payer identifier for enhanced analysis"
        },
        "output_includes": [
            "Parsed claim and service line data",
            "Compliance findings per service line",
            "Severity levels (INFO, WARN, FAIL)",
            "Specific recommendations for each finding",
            "Summary comment with next steps"
        ],
        "common_findings": {
            "MUE_VIOLATION": "Units exceed maximum allowable per CMS",
            "NCCI_PTP_BUNDLING": "Codes bundle per NCCI rules",
            "NCCI_EM_BUNDLING": "E/M service bundles with procedure",
            "CARC_CO97_BUNDLING": "Payer-specific bundling policy"
        }
    }
