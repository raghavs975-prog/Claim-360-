"""
Medical coding rules engine for NCCI/MUE validation and compliance checking
"""
from typing import List, Dict, Tuple, Optional
from app.models import ServiceLine, Finding, FindingSeverity
from app.database import get_mue_data, get_ncci_data, get_ncci_em_data

def is_evaluation_management_code(code: str) -> bool:
    """
    Determine if a CPT code is an Evaluation and Management (E/M) code
    
    Args:
        code: CPT code to check
        
    Returns:
        True if code is in E/M range (99200-99499)
    """
    if not code.isdigit():
        return False
    
    try:
        code_num = int(code)
        return 99200 <= code_num <= 99499
    except ValueError:
        return False

def check_mue_compliance(service_line: ServiceLine) -> List[Finding]:
    """
    Check Medically Unlikely Edits (MUE) compliance for a service line
    
    Args:
        service_line: Service line to validate
        
    Returns:
        List of MUE-related findings
    """
    findings: List[Finding] = []
    mue_data = get_mue_data()
    
    if service_line.cpt in mue_data:
        max_units, adjudication_indicator = mue_data[service_line.cpt]
        
        if service_line.units > max_units:
            # Units exceed MUE limit
            findings.append(Finding(
                code="MUE_VIOLATION",
                severity=FindingSeverity.FAIL,
                message=f"Units {service_line.units} exceed MUE limit {max_units} (AI={adjudication_indicator}) for {service_line.cpt}",
                recommendation=f"Reduce units to {max_units} or provide medical documentation justifying additional units per AI={adjudication_indicator} guidelines."
            ))
        else:
            # Units within acceptable range
            findings.append(Finding(
                code="MUE_COMPLIANT",
                severity=FindingSeverity.INFO,
                message=f"Units {service_line.units} within MUE limit {max_units} (AI={adjudication_indicator}) for {service_line.cpt}",
                recommendation=None
            ))
    else:
        # No MUE data available
        findings.append(Finding(
            code="MUE_NO_DATA",
            severity=FindingSeverity.INFO,
            message=f"No MUE data available for {service_line.cpt}",
            recommendation="Review current CMS MUE files for latest limits."
        ))
    
    return findings

def check_ncci_compliance(service_line: ServiceLine, sibling_codes: List[str]) -> List[Finding]:
    """
    Check National Correct Coding Initiative (NCCI) compliance
    
    Args:
        service_line: Primary service line to validate
        sibling_codes: Other codes billed on same date of service
        
    Returns:
        List of NCCI-related findings
    """
    findings: List[Finding] = []
    ncci_data = get_ncci_data()
    ncci_em_data = get_ncci_em_data()
    
    primary_code = service_line.cpt
    
    for other_code in sibling_codes:
        if other_code == primary_code:
            continue
        
        # Check E/M to procedure NCCI rules
        if is_evaluation_management_code(other_code):
            em_pair = (other_code, primary_code)
            if em_pair in ncci_em_data:
                modifier_25_allowed = ncci_em_data[em_pair]
                if modifier_25_allowed:
                    findings.append(Finding(
                        code="NCCI_EM_BUNDLING",
                        severity=FindingSeverity.WARN,
                        message=f"E/M code {other_code} may bundle with {primary_code}",
                        recommendation="Use modifier -25 on E/M service if significant, separately identifiable service is documented."
                    ))
        
        # Check Procedure-to-Procedure (PTP) NCCI rules
        ptp_pair1 = (primary_code, other_code)
        ptp_pair2 = (other_code, primary_code)
        
        if ptp_pair1 in ncci_data:
            modifier_allowed = ncci_data[ptp_pair1] == 1
            if modifier_allowed:
                findings.append(Finding(
                    code="NCCI_PTP_BUNDLING",
                    severity=FindingSeverity.WARN,
                    message=f"{primary_code} bundles with {other_code} per NCCI PTP rules",
                    recommendation="Consider modifier -59 or X{EPSU} if services are distinct and separately identifiable with proper documentation."
                ))
            else:
                findings.append(Finding(
                    code="NCCI_PTP_MUTUALLY_EXCLUSIVE",
                    severity=FindingSeverity.FAIL,
                    message=f"{primary_code} is mutually exclusive with {other_code} per NCCI PTP rules",
                    recommendation="Do not bill both codes on same date of service. Choose the most appropriate primary service based on documentation."
                ))
        
        elif ptp_pair2 in ncci_data:
            modifier_allowed = ncci_data[ptp_pair2] == 1
            if modifier_allowed:
                findings.append(Finding(
                    code="NCCI_PTP_BUNDLING",
                    severity=FindingSeverity.WARN,
                    message=f"{other_code} bundles with {primary_code} per NCCI PTP rules",
                    recommendation="Consider modifier -59 or X{EPSU} if services are distinct and separately identifiable with proper documentation."
                ))
            else:
                findings.append(Finding(
                    code="NCCI_PTP_MUTUALLY_EXCLUSIVE",
                    severity=FindingSeverity.FAIL,
                    message=f"{other_code} is mutually exclusive with {primary_code} per NCCI PTP rules",
                    recommendation="Do not bill both codes on same date of service. Choose the most appropriate primary service based on documentation."
                ))
    
    return findings

def interpret_denial_codes(service_line: ServiceLine) -> List[Finding]:
    """
    Interpret CARC/RARC denial codes and provide recommendations
    
    Args:
        service_line: Service line with denial codes
        
    Returns:
        List of findings based on denial code interpretation
    """
    findings: List[Finding] = []
    
    for denial in service_line.denials:
        code = denial.code
        denial_type = denial.type
        
        if denial_type == "CARC":
            if code.startswith("CO"):
                # Contractual Obligation
                if "97" in code:
                    findings.append(Finding(
                        code="CARC_CO97_BUNDLING",
                        severity=FindingSeverity.INFO,
                        message="Service bundled per payer policy (CO97)",
                        recommendation="Validate against NCCI rules. If modifier is allowed, apply -59/X{EPSU} for distinct services or -25 for significant E/M when criteria are met."
                    ))
                elif "234" in code:
                    findings.append(Finding(
                        code="CARC_CO234_DUPLICATE",
                        severity=FindingSeverity.WARN,
                        message="Duplicate service (CO234)",
                        recommendation="Review claim for duplicate billing. Ensure proper date spans and distinct services."
                    ))
            elif code.startswith("PR"):
                # Patient Responsibility
                findings.append(Finding(
                    code="CARC_PATIENT_RESPONSIBILITY",
                    severity=FindingSeverity.INFO,
                    message=f"Patient responsibility: {code}",
                    recommendation="Verify patient benefits and collect appropriate copay/deductible/coinsurance."
                ))
        
        elif denial_type == "RARC" and code:
            # Remittance Advice Remark Codes
            findings.append(Finding(
                code=f"RARC_{code}",
                severity=FindingSeverity.INFO,
                message=f"Additional information: RARC {code}",
                recommendation="Review payer-specific requirements and resubmit with additional documentation if needed."
            ))
    
    return findings

def evaluate_service_line(service_line: ServiceLine, sibling_codes: List[str]) -> List[Finding]:
    """
    Comprehensive evaluation of a service line for compliance issues
    
    Args:
        service_line: Service line to evaluate
        sibling_codes: Other codes billed on same date of service
        
    Returns:
        Combined list of all compliance findings
    """
    all_findings: List[Finding] = []
    
    # Check MUE compliance
    all_findings.extend(check_mue_compliance(service_line))
    
    # Check NCCI compliance
    all_findings.extend(check_ncci_compliance(service_line, sibling_codes))
    
    # Interpret denial codes
    all_findings.extend(interpret_denial_codes(service_line))
    
    return all_findings

def generate_analysis_comment(findings_per_line: Dict[int, List[Finding]], payer_id: Optional[str] = None) -> str:
    """
    Generate comprehensive analysis comment based on findings
    
    Args:
        findings_per_line: Dictionary mapping line numbers to findings
        payer_id: Optional payer identifier
        
    Returns:
        Formatted analysis comment with recommendations
    """
    recommendations = []
    
    # Collect actionable recommendations from all findings
    for line_findings in findings_per_line.values():
        for finding in line_findings:
            if finding.recommendation and finding.severity in (FindingSeverity.FAIL, FindingSeverity.WARN):
                recommendations.append(f"- {finding.recommendation}")
    
    # Remove duplicates while preserving order
    unique_recommendations = []
    for rec in recommendations:
        if rec not in unique_recommendations:
            unique_recommendations.append(rec)
    
    # Generate default recommendations if none found
    if not unique_recommendations:
        unique_recommendations = [
            "- Review payer-specific policies and LCD/NCD guidelines",
            "- Ensure proper documentation supports billed services", 
            "- Consider reprocessing or appeal within timely filing limits"
        ]
    
    payer_label = payer_id if payer_id else "Unknown Payer"
    
    comment = (
        f"ERA Compliance Analysis Summary\n"
        f"Payer: {payer_label}\n"
        f"Analysis based on NCCI/MUE rules and CARC/RARC interpretation:\n\n"
        + "\n".join(unique_recommendations) +
        f"\n\nRecommended Actions:\n"
        f"- Review supporting documentation for medical necessity\n"
        f"- Validate modifier usage and NCCI compliance\n"
        f"- Submit appeals with additional documentation as applicable\n"
        f"- Ensure future claims comply with identified requirements"
    )
    
    return comment
