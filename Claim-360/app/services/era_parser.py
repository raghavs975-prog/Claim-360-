"""
ERA (835 EDI) parsing service
Handles Electronic Remittance Advice document parsing and claim extraction
"""
from typing import List, Optional
from app.models import Claim, ServiceLine, Remark, RemarkType

# EDI segment delimiters
SEG = "~"  # Segment terminator
ELEM = "*"  # Element separator
COMP = ":"  # Component separator

def parse_amount(value: str) -> float:
    """Safely parse monetary amounts from EDI"""
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0

def parse_835_edi(text_835: str) -> List[Claim]:
    """
    Parse 835 EDI text and extract claims with service lines
    
    Args:
        text_835: Raw 835 EDI text content
        
    Returns:
        List of parsed claims with service lines and adjustments
    """
    if not text_835 or not text_835.strip():
        return []
    
    # Split into segments and filter empty ones
    segments = [seg.strip() for seg in text_835.strip().split(SEG) if seg.strip()]
    
    claims: List[Claim] = []
    current_claim: Optional[Claim] = None
    current_service: Optional[ServiceLine] = None
    
    for raw_segment in segments:
        elements = raw_segment.split(ELEM)
        if not elements:
            continue
            
        segment_tag = elements[0]
        
        if segment_tag == "CLP":
            # Claim Payment Information
            # Save previous service line to current claim
            if current_service and current_claim:
                current_claim.lines.append(current_service)
                current_service = None
            
            # Save previous claim to results
            if current_claim:
                claims.append(current_claim)
            
            # Start new claim
            if len(elements) >= 5:
                claim_id = elements[1]
                # Skip claim status code (elements[2])
                total_charge = parse_amount(elements[3])
                total_paid = parse_amount(elements[4])
                
                current_claim = Claim(
                    claim_id=claim_id,
                    total_charge=total_charge,
                    total_paid=total_paid,
                    lines=[]
                )
        
        elif segment_tag == "SVC" and current_claim:
            # Service Payment Information
            # Save previous service line
            if current_service:
                current_claim.lines.append(current_service)
            
            if len(elements) >= 4:
                # Parse composite service code (HC:CPT:modifier1:modifier2...)
                service_code_composite = elements[1].split(COMP)
                cpt_code = service_code_composite[1] if len(service_code_composite) > 1 else ""
                modifiers = service_code_composite[2:] if len(service_code_composite) > 2 else []
                
                charge_amount = parse_amount(elements[2])
                paid_amount = parse_amount(elements[3])
                units = parse_amount(elements[5]) if len(elements) > 5 else 1.0
                
                current_service = ServiceLine(
                    cpt=cpt_code,
                    modifiers=modifiers,
                    units=units,
                    charge=charge_amount,
                    paid=paid_amount,
                    denials=[]
                )
        
        elif segment_tag == "CAS" and current_service:
            # Claim Adjustment Segment
            if len(elements) >= 3:
                adjustment_group = elements[1]  # CO, CR, OA, PI, PR
                
                # Process adjustment reason codes in triplets (code, amount, quantity)
                index = 2
                while index + 1 < len(elements):
                    reason_code = elements[index]
                    # adjustment_amount = parse_amount(elements[index + 1]) if index + 1 < len(elements) else 0
                    # adjustment_quantity = parse_amount(elements[index + 2]) if index + 2 < len(elements) else 0
                    
                    # Create remark with group prefix (e.g., "CO97", "PR1")
                    remark_code = f"{adjustment_group}{reason_code}"
                    current_service.denials.append(
                        Remark(code=remark_code, type=RemarkType.CARC)
                    )
                    
                    index += 3
        
        elif segment_tag == "LQ" and current_service:
            # Healthcare Remark Code (RARC)
            if len(elements) >= 3:
                qualifier = elements[1]  # HE = Healthcare, RX = Prescription
                if qualifier in ("HE", "RX"):
                    remark_code = elements[2]
                    current_service.denials.append(
                        Remark(code=remark_code, type=RemarkType.RARC)
                    )
    
    # Don't forget to save the last service line and claim
    if current_service and current_claim:
        current_claim.lines.append(current_service)
    if current_claim:
        claims.append(current_claim)
    
    return claims

def validate_edi_format(text_835: str) -> bool:
    """
    Validate basic 835 EDI format requirements
    
    Args:
        text_835: Raw EDI text
        
    Returns:
        True if basic format is valid
    """
    if not text_835:
        return False
    
    # Check for required segments
    required_segments = ["ISA", "GS", "ST", "BPR"]
    for segment in required_segments:
        if segment not in text_835:
            return False
    
    # Check for proper segment terminators
    if SEG not in text_835:
        return False
    
    return True
