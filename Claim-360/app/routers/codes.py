"""
Medical Codes Router
Handles CPT code facts, descriptors, and related medical coding information
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import List, Dict
from app.models import CodeFacts, MUEInfo
from app.services.ama_client import ama_client
from app.database import get_mue_data, get_ncci_data

router = APIRouter()

@router.get("/{code}", response_model=CodeFacts)
async def get_code_facts(code: str):
    """
    Retrieve comprehensive facts about a medical code
    
    This endpoint provides:
    - Official AMA CPT descriptors (short and long)
    - MUE (Medically Unlikely Edits) information
    - Related NCCI code pairs
    - Copyright and attribution information
    
    Args:
        code: CPT/HCPCS code to lookup
        
    Returns:
        Comprehensive code information including descriptors and compliance data
        
    Raises:
        HTTPException: If code format is invalid
    """
    try:
        # Validate code format (basic CPT format check)
        if not code or len(code.strip()) < 4:
            raise HTTPException(
                status_code=400,
                detail="Invalid code format. Please provide a valid CPT/HCPCS code."
            )
        
        code = code.strip().upper()
        
        # Get code descriptor from AMA API
        descriptor = await ama_client.get_descriptor(code)
        
        # Get MUE information
        mue_data = get_mue_data()
        mue_info = None
        if code in mue_data:
            max_units, ai = mue_data[code]
            mue_info = {"value": max_units, "ai": ai}
        
        # Get related NCCI pairs
        ncci_data = get_ncci_data()
        related_codes = []
        
        # Find codes that have NCCI relationships with the requested code
        for (code1, code2), modifier_allowed in ncci_data.items():
            if code1 == code:
                related_codes.append(code2)
            elif code2 == code:
                related_codes.append(code1)
        
        # Remove duplicates and sort
        unique_related_codes = sorted(list(set(related_codes)))
        
        return CodeFacts(
            code=code,
            descriptor=descriptor,
            mue=mue_info,
            ncci_pairs=unique_related_codes
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving code facts: {str(e)}"
        )

@router.get("/{code}/mue", response_model=MUEInfo)
async def get_code_mue(code: str):
    """
    Get MUE (Medically Unlikely Edits) information for a specific code
    
    Args:
        code: CPT/HCPCS code to lookup
        
    Returns:
        MUE value and adjudication indicator
        
    Raises:
        HTTPException: If code not found in MUE database
    """
    try:
        code = code.strip().upper()
        mue_data = get_mue_data()
        
        if code not in mue_data:
            raise HTTPException(
                status_code=404,
                detail=f"MUE data not found for code {code}. Code may not have MUE limits or data needs to be updated."
            )
        
        max_units, ai = mue_data[code]
        return MUEInfo(value=max_units, ai=ai)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving MUE data: {str(e)}"
        )

@router.get("/{code}/ncci")
async def get_code_ncci_pairs(code: str):
    """
    Get NCCI relationships for a specific code
    
    Args:
        code: CPT/HCPCS code to lookup
        
    Returns:
        NCCI relationships with modifier information
    """
    try:
        code = code.strip().upper()
        ncci_data = get_ncci_data()
        
        relationships = []
        
        # Find all NCCI relationships for this code
        for (code1, code2), modifier_allowed in ncci_data.items():
            if code1 == code:
                relationships.append({
                    "related_code": code2,
                    "relationship": "column_1_to_column_2",
                    "modifier_allowed": bool(modifier_allowed),
                    "description": "Primary code bundles with related code" if not modifier_allowed else "Bundling can be bypassed with appropriate modifier"
                })
            elif code2 == code:
                relationships.append({
                    "related_code": code1, 
                    "relationship": "column_2_to_column_1",
                    "modifier_allowed": bool(modifier_allowed),
                    "description": "Related code bundles with primary code" if not modifier_allowed else "Bundling can be bypassed with appropriate modifier"
                })
        
        return {
            "code": code,
            "ncci_relationships": relationships,
            "total_relationships": len(relationships)
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving NCCI relationships: {str(e)}"
        )

@router.post("/batch")
async def get_batch_code_facts(codes: List[str]):
    """
    Get code facts for multiple codes in a single request
    
    Args:
        codes: List of CPT/HCPCS codes to lookup
        
    Returns:
        Dictionary mapping codes to their facts
    """
    try:
        if len(codes) > 50:
            raise HTTPException(
                status_code=400,
                detail="Maximum 50 codes allowed per batch request"
            )
        
        # Clean and validate codes
        clean_codes = [code.strip().upper() for code in codes if code.strip()]
        
        if not clean_codes:
            raise HTTPException(
                status_code=400,
                detail="No valid codes provided"
            )
        
        # Get batch descriptors from AMA API
        descriptors = await ama_client.batch_lookup(clean_codes)
        
        # Get MUE and NCCI data
        mue_data = get_mue_data()
        ncci_data = get_ncci_data()
        
        results = {}
        
        for code in clean_codes:
            # MUE info
            mue_info = None
            if code in mue_data:
                max_units, ai = mue_data[code]
                mue_info = {"value": max_units, "ai": ai}
            
            # NCCI pairs
            related_codes = []
            for (code1, code2), modifier_allowed in ncci_data.items():
                if code1 == code:
                    related_codes.append(code2)
                elif code2 == code:
                    related_codes.append(code1)
            
            unique_related_codes = sorted(list(set(related_codes)))
            
            results[code] = {
                "code": code,
                "descriptor": descriptors.get(code, {"status": "not_found"}),
                "mue": mue_info,
                "ncci_pairs": unique_related_codes
            }
        
        return {
            "results": results,
            "processed_count": len(results)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing batch request: {str(e)}"
        )

@router.get("/help/codes")
async def get_codes_help():
    """
    Get help information for medical codes endpoints
    
    Returns:
        Documentation for code lookup capabilities
    """
    return {
        "endpoints": {
            "/code-facts/{code}": "Get comprehensive facts about a medical code",
            "/code-facts/{code}/mue": "Get MUE information for a specific code", 
            "/code-facts/{code}/ncci": "Get NCCI relationships for a specific code",
            "/code-facts/batch": "Get facts for multiple codes (max 50)"
        },
        "supported_codes": [
            "CPT codes (e.g., 99213, 36415)",
            "HCPCS codes (e.g., J1100, A4649)"
        ],
        "data_sources": {
            "descriptors": "AMA CPT Developer API (requires valid API key)",
            "mue": "CMS Medically Unlikely Edits files",
            "ncci": "CMS National Correct Coding Initiative files"
        },
        "mue_adjudication_indicators": {
            "0": "MAI (Medical unlikely edit applied to line items)",
            "1": "MAI (Medical unlikely edit applied to date of service)",
            "2": "MAI with potential override",
            "3": "MAI with conditional override"
        },
        "ncci_relationships": {
            "modifier_allowed_true": "Bundling can be bypassed with appropriate modifier (-59, X{EPSU})",
            "modifier_allowed_false": "Codes are mutually exclusive, cannot be billed together"
        }
    }
