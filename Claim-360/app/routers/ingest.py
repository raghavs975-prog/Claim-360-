"""
Data Ingestion Router
Handles ingestion of payer data, MUE/NCCI rules, and policy documents
"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Body
from typing import List, Dict, Any
import io
import csv
from app.models import PayerRow, PolicyIngestionRequest, IngestionResponse
from app.database import (
    add_payer, get_payers_count, add_mue_rules, get_mue_count,
    add_ncci_rules, get_ncci_count, add_policy_chunk, get_policy_chunks_count
)

router = APIRouter()

@router.post("/payer", response_model=IngestionResponse)
async def ingest_payer(payer_data: PayerRow):
    """
    Ingest payer directory information
    
    This endpoint allows adding or updating payer contact information including:
    - Basic payer identification and contact details
    - Appeals processes and contact information
    - Timely filing limits for different claim types
    - Provider portal information
    
    Args:
        payer_data: Complete payer information model
        
    Returns:
        Success response with total payer count
    """
    try:
        add_payer(payer_data.payer_id, payer_data.dict())
        total_count = get_payers_count()
        
        return IngestionResponse(
            ok=True,
            message=f"Payer {payer_data.payer_id} ({payer_data.name}) successfully ingested",
            count=total_count
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error ingesting payer data: {str(e)}"
        )

@router.post("/mue-csv", response_model=IngestionResponse)
async def ingest_mue_csv(file: UploadFile = File(...)):
    """
    Ingest MUE (Medically Unlikely Edits) rules from CSV file
    
    Expected CSV format:
    - code: CPT/HCPCS code
    - mue_value: Maximum allowable units
    - adjudication_indicator: AI value (0-3)
    
    Args:
        file: CSV file containing MUE rules
        
    Returns:
        Success response with number of rules processed
    """
    try:
        if not file.filename or not file.filename.lower().endswith('.csv'):
            raise HTTPException(
                status_code=400,
                detail="Please upload a CSV file with .csv extension"
            )
        
        # Read and decode file content
        content = await file.read()
        try:
            text_content = content.decode('utf-8')
        except UnicodeDecodeError:
            text_content = content.decode('utf-8-sig')  # Handle BOM
        
        # Parse CSV
        csv_reader = csv.DictReader(io.StringIO(text_content))
        
        processed_count = 0
        errors = []
        
        for row_num, row in enumerate(csv_reader, 1):
            try:
                code = row.get('code', '').strip()
                if not code:
                    errors.append(f"Row {row_num}: Missing code")
                    continue
                
                mue_value = int(float(row.get('mue_value', 0)))
                if mue_value <= 0:
                    errors.append(f"Row {row_num}: Invalid MUE value for {code}")
                    continue
                
                ai = int(row.get('adjudication_indicator', 0))
                if ai not in [0, 1, 2, 3]:
                    errors.append(f"Row {row_num}: Invalid AI value for {code}")
                    continue
                
                add_mue_rules(code, mue_value, ai)
                processed_count += 1
                
            except Exception as row_error:
                errors.append(f"Row {row_num}: {str(row_error)}")
        
        if errors and processed_count == 0:
            raise HTTPException(
                status_code=400,
                detail=f"No valid MUE rules processed. Errors: {'; '.join(errors[:5])}"
            )
        
        total_count = get_mue_count()
        message = f"Successfully processed {processed_count} MUE rules"
        if errors:
            message += f" ({len(errors)} errors encountered)"
        
        return IngestionResponse(
            ok=True,
            message=message,
            count=total_count
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing MUE CSV: {str(e)}"
        )

@router.post("/ncci-csv", response_model=IngestionResponse)
async def ingest_ncci_csv(file: UploadFile = File(...)):
    """
    Ingest NCCI (National Correct Coding Initiative) rules from CSV file
    
    Expected CSV format for PTP (Procedure-to-Procedure) pairs:
    - column1: Primary CPT code
    - column2: Secondary CPT code  
    - modifier_allowed: 0 (mutually exclusive) or 1 (modifier allowed)
    
    Expected CSV format for E/M pairs:
    - em_code: E/M code
    - procedure_code: Procedure code
    - em_modifier_25_ok: 1 if modifier -25 allowed
    
    Args:
        file: CSV file containing NCCI rules
        
    Returns:
        Success response with number of rules processed
    """
    try:
        if not file.filename or not file.filename.lower().endswith('.csv'):
            raise HTTPException(
                status_code=400,
                detail="Please upload a CSV file with .csv extension"
            )
        
        # Read and decode file content
        content = await file.read()
        try:
            text_content = content.decode('utf-8')
        except UnicodeDecodeError:
            text_content = content.decode('utf-8-sig')  # Handle BOM
        
        # Parse CSV
        csv_reader = csv.DictReader(io.StringIO(text_content))
        
        ptp_count = 0
        em_count = 0
        errors = []
        
        for row_num, row in enumerate(csv_reader, 1):
            try:
                # Process PTP pairs
                if row.get('column1') and row.get('column2'):
                    code1 = row['column1'].strip()
                    code2 = row['column2'].strip()
                    modifier_allowed = int(row.get('modifier_allowed', 0))
                    
                    if code1 and code2:
                        add_ncci_rules('ptp', code1, code2, modifier_allowed)
                        ptp_count += 1
                
                # Process E/M pairs
                if row.get('em_code') and row.get('procedure_code'):
                    em_code = row['em_code'].strip()
                    proc_code = row['procedure_code'].strip()
                    modifier_25_ok = int(row.get('em_modifier_25_ok', 1))
                    
                    if em_code and proc_code:
                        add_ncci_rules('em', em_code, proc_code, modifier_25_ok)
                        em_count += 1
                        
            except Exception as row_error:
                errors.append(f"Row {row_num}: {str(row_error)}")
        
        total_processed = ptp_count + em_count
        
        if errors and total_processed == 0:
            raise HTTPException(
                status_code=400,
                detail=f"No valid NCCI rules processed. Errors: {'; '.join(errors[:5])}"
            )
        
        total_count = get_ncci_count()
        message = f"Successfully processed {ptp_count} PTP pairs and {em_count} E/M pairs"
        if errors:
            message += f" ({len(errors)} errors encountered)"
        
        return IngestionResponse(
            ok=True,
            message=message,
            count=total_count
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing NCCI CSV: {str(e)}"
        )

@router.post("/policy", response_model=IngestionResponse)
async def ingest_policy(request: PolicyIngestionRequest):
    """
    Ingest policy document for RAG-powered recommendations
    
    This endpoint accepts policy document text for processing and storage.
    The text will be chunked and prepared for vector similarity search
    to provide contextual recommendations during ERA analysis.
    
    Args:
        request: Policy ingestion request with payer info and text content
        
    Returns:
        Success response with total policy chunks count
    """
    try:
        if not request.text.strip():
            raise HTTPException(
                status_code=400,
                detail="Policy text cannot be empty"
            )
        
        if len(request.text) < 50:
            raise HTTPException(
                status_code=400,
                detail="Policy text too short. Please provide meaningful policy content."
            )
        
        # For MVP, store the entire text as a single chunk
        # In production, this would be chunked and vectorized
        chunk_data = {
            "payer_id": request.payer_id,
            "lob": request.lob,
            "text": request.text,
            "citation": request.citation,
            "length": len(request.text),
            "word_count": len(request.text.split())
        }
        
        add_policy_chunk(chunk_data)
        total_count = get_policy_chunks_count()
        
        return IngestionResponse(
            ok=True,
            message=f"Policy document ingested for payer {request.payer_id} (LOB: {request.lob or 'General'})",
            count=total_count
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error ingesting policy document: {str(e)}"
        )

@router.get("/status")
async def get_ingestion_status():
    """
    Get current status of ingested data
    
    Returns:
        Summary of all ingested data counts and status
    """
    try:
        return {
            "status": "operational",
            "data_summary": {
                "payers": get_payers_count(),
                "mue_rules": get_mue_count(), 
                "ncci_rules": get_ncci_count(),
                "policy_chunks": get_policy_chunks_count()
            },
            "last_updated": "Real-time counts",
            "storage": "In-memory (MVP) - ready for PostgreSQL migration"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving ingestion status: {str(e)}"
        )

@router.get("/help")
async def get_ingestion_help():
    """
    Get help information for data ingestion endpoints
    
    Returns:
        Documentation for all ingestion capabilities
    """
    return {
        "endpoints": {
            "/ingest/payer": {
                "method": "POST",
                "description": "Add/update payer directory information",
                "required_fields": ["payer_id", "name", "lob"],
                "optional_fields": ["phone", "fax", "appeals_fax", "portal_url", "tfl_initial", "tfl_corrected", "tfl_appeal"]
            },
            "/ingest/mue-csv": {
                "method": "POST", 
                "description": "Upload MUE rules from CMS CSV files",
                "format": "CSV with columns: code, mue_value, adjudication_indicator",
                "source": "Download from CMS.gov MUE files"
            },
            "/ingest/ncci-csv": {
                "method": "POST",
                "description": "Upload NCCI rules from CMS CSV files", 
                "format": "CSV with PTP pairs (column1, column2, modifier_allowed) and/or E/M pairs (em_code, procedure_code, em_modifier_25_ok)",
                "source": "Download from CMS.gov NCCI files"
            },
            "/ingest/policy": {
                "method": "POST",
                "description": "Ingest policy documents for RAG recommendations",
                "required_fields": ["payer_id", "text"],
                "use_case": "LCD/NCD guidelines, payer-specific policies"
            }
        },
        "data_sources": {
            "cms_mue": "https://www.cms.gov/medicare/coding-billing/ncci/mue",
            "cms_ncci": "https://www.cms.gov/medicare/coding-billing/ncci/ncci-policy-manual",
            "payer_policies": "Payer websites, provider manuals, LCD/NCD documents"
        },
        "migration_ready": {
            "database": "PostgreSQL with pgvector for embeddings",
            "search": "Elasticsearch for policy document search",
            "apis": "AMA CPT Developer API for official descriptors"
        }
    }
