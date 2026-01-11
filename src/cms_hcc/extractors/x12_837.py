"""
X12 837 Claims Extractor
========================

Extracts service-level data from X12 837 Professional (837P) and
Institutional (837I) claims following the 5010 transaction standard.
"""

from typing import List, Optional, Dict, Tuple
from pydantic import BaseModel

from cms_hcc.schemas import ServiceRecord


# =============================================================================
# Constants
# =============================================================================

TRANSACTION_TYPES = {
    "005010X222A1": "837P",  # Professional
    "005010X223A2": "837I",  # Institutional
}


# =============================================================================
# Parsing Context Models
# =============================================================================

class HierarchyContext(BaseModel):
    """Tracks position in the 837 hierarchical structure."""
    billing_provider_npi: Optional[str] = None
    subscriber_patient_id: Optional[str] = None
    patient_patient_id: Optional[str] = None
    current_level_code: Optional[str] = None
    current_level_id: Optional[str] = None


class ClaimContext(BaseModel):
    """Tracks claim-level data that resets for each CLM segment."""
    claim_id: Optional[str] = None
    diagnosis_lookup: Dict[str, str] = {}
    facility_type_code: Optional[str] = None
    service_type_code: Optional[str] = None
    rendering_provider_npi: Optional[str] = None
    provider_taxonomy: Optional[str] = None
    last_nm1_qualifier: Optional[str] = None


# =============================================================================
# Utility Functions
# =============================================================================

def parse_x12_date(date_str: str) -> Optional[str]:
    """Convert 8-digit date (YYYYMMDD) to ISO format (YYYY-MM-DD)."""
    if not isinstance(date_str, str) or len(date_str) != 8:
        return None
    try:
        year, month, day = int(date_str[:4]), int(date_str[4:6]), int(date_str[6:8])
        if not (1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31):
            return None
        return f"{year:04d}-{month:02d}-{day:02d}"
    except ValueError:
        return None


def parse_numeric(value_str: str) -> Optional[float]:
    """Convert string to float, return None if invalid."""
    try:
        return float(value_str)
    except (ValueError, TypeError):
        return None


def get_element(segment: List[str], index: int, default: Optional[str] = None) -> Optional[str]:
    """Safely get value from segment at given index."""
    return segment[index] if len(segment) > index else default


def parse_diagnosis_segment(segment: List[str]) -> Dict[str, str]:
    """Extract diagnosis codes from HI segment."""
    diagnosis_map = {}
    for position, element in enumerate(segment[1:], 1):
        if ":" not in element:
            continue
        qualifier, code = element.split(":")[:2]
        # ABK: Primary Diagnosis
        # ABF: Secondary Diagnosis
        # ABJ: Admitting Diagnosis
        if qualifier in {"ABK", "ABF", "ABJ"}:
            diagnosis_map[str(position)] = code
    return diagnosis_map


def extract_service_line_details(
    segments: List[List[str]], start_index: int
) -> Tuple[Optional[str], Optional[str]]:
    """Extract NDC and service date from service line segments."""
    ndc_code = None
    service_date = None

    for seg in segments[start_index:]:
        if seg[0] in ["LX", "CLM", "SE"]:
            break
        if len(seg) > 3:
            # LIN segment contains NDC
            if seg[0] == "LIN" and seg[2] == "N4":
                ndc_code = seg[3]
            # DTP segment contains service date
            elif seg[0] == "DTP" and seg[1] in {"472", "434"} and seg[2].endswith("D8"):
                if seg[3]:
                    service_date = parse_x12_date(
                        seg[3][:8] if len(seg[3]) >= 8 else seg[3]
                    )
        if ndc_code and service_date:
            break

    return ndc_code, service_date


def split_into_transactions(segments: List[List[str]]) -> List[List[List[str]]]:
    """
    Split segments into individual transactions based on ST/SE boundaries.
    
    Each ST...SE block represents one complete transaction set.
    """
    transactions = []
    current_transaction = []
    in_transaction = False
    st_control_number = None

    for segment in segments:
        if len(segment) < 1:
            continue

        segment_id = segment[0]

        if segment_id == "ST":
            # Start new transaction
            if current_transaction:
                transactions.append(current_transaction)
            current_transaction = [segment]
            in_transaction = True
            st_control_number = segment[2] if len(segment) > 2 else None

        elif segment_id == "SE":
            # End current transaction
            if in_transaction:
                current_transaction.append(segment)
                se_control_number = segment[2] if len(segment) > 2 else None
                if st_control_number != se_control_number:
                    print(
                        f"Warning: ST/SE control numbers don't match: "
                        f"{st_control_number} != {se_control_number}"
                    )
                transactions.append(current_transaction)
                current_transaction = []
                in_transaction = False
                st_control_number = None

        elif in_transaction:
            current_transaction.append(segment)

    # Handle unclosed transaction (malformed file)
    if current_transaction:
        print("Warning: Unclosed transaction found (missing SE segment)")
        transactions.append(current_transaction)

    return transactions


# =============================================================================
# Main Parsing Logic
# =============================================================================

def parse_transaction_to_services(
    segments: List[List[str]], claim_type: str
) -> List[ServiceRecord]:
    """
    Extract service-level data from 837 Professional or Institutional claims.

    Handles the 837 hierarchical structure:
        Billing Provider (2000A)
        └── Subscriber (2000B)
            └── Patient (2000C) [if different from subscriber]
                └── Claim (2300)
                    ├── Service Line 1 (2400)
                    ├── Service Line 2 (2400)
                    └── Service Line N (2400)

    Args:
        segments: List of parsed X12 segments
        claim_type: "837P" or "837I"

    Returns:
        List of ServiceRecord objects
    """
    services = []
    hierarchy = HierarchyContext()
    claim = ClaimContext()

    for i, segment in enumerate(segments):
        if len(segment) < 2:
            continue

        segment_id = segment[0]

        # ===== HIERARCHY LEVEL TRACKING =====
        if segment_id == "HL" and len(segment) >= 4:
            level_id = segment[1]
            level_code = segment[3]

            hierarchy.current_level_id = level_id
            hierarchy.current_level_code = level_code

            if level_code == "20":  # Billing Provider
                hierarchy.billing_provider_npi = None
                hierarchy.subscriber_patient_id = None
                hierarchy.patient_patient_id = None
                claim = ClaimContext()

            elif level_code == "22":  # Subscriber
                hierarchy.subscriber_patient_id = None
                hierarchy.patient_patient_id = None
                claim = ClaimContext()

            elif level_code == "23":  # Patient
                hierarchy.patient_patient_id = None
                claim = ClaimContext()

        # ===== NAME/IDENTIFICATION (NM1) =====
        elif segment_id == "NM1" and len(segment) > 1:
            qualifier = segment[1]
            claim.last_nm1_qualifier = qualifier

            # Billing Provider (2010AA)
            if qualifier == "85" and len(segment) > 8 and segment[8] == "XX":
                hierarchy.billing_provider_npi = get_element(segment, 9)

            # Subscriber or Patient (2010BA)
            elif qualifier == "IL":
                patient_id = get_element(segment, 9)
                if hierarchy.current_level_code == "22":
                    hierarchy.subscriber_patient_id = patient_id
                    hierarchy.patient_patient_id = None
                elif hierarchy.current_level_code == "23":
                    hierarchy.patient_patient_id = patient_id
                else:
                    hierarchy.subscriber_patient_id = patient_id

            # Patient (2010CA)
            elif qualifier == "QC":
                hierarchy.patient_patient_id = get_element(segment, 9)

            # Rendering Provider (2310D)
            elif qualifier == "82" and len(segment) > 8 and segment[8] == "XX":
                claim.rendering_provider_npi = get_element(segment, 9)

        # ===== PROVIDER SPECIALTY (PRV) =====
        elif segment_id == "PRV" and len(segment) > 3 and segment[1] == "PE":
            if claim.last_nm1_qualifier == "82":
                claim.provider_taxonomy = get_element(segment, 3)

        # ===== CLAIM (CLM) =====
        elif segment_id == "CLM":
            claim = ClaimContext()
            claim.claim_id = segment[1] if len(segment) > 1 else None

            # Parse Type of Bill for institutional claims
            if claim_type == "837I" and len(segment) > 5 and segment[5] and ":" in segment[5]:
                claim.facility_type_code = segment[5][0] if segment[5] else None
                claim.service_type_code = segment[5][1] if len(segment[5]) > 1 else None

        # ===== DIAGNOSIS CODES (HI) =====
        elif segment_id == "HI":
            new_diagnoses = parse_diagnosis_segment(segment)
            # Re-index for multiple HI segments in same claim
            offset = len(claim.diagnosis_lookup)
            for pos, code in new_diagnoses.items():
                claim.diagnosis_lookup[str(int(pos) + offset)] = code

        # ===== SERVICE LINES (SV1/SV2) =====
        elif segment_id in ["SV1", "SV2"]:
            linked_diagnoses = []
            procedure_code = None
            modifiers = []
            units = None
            place_of_service = None

            if segment_id == "SV1":
                # Professional service line
                proc_info = get_element(segment, 1, "").split(":")
                procedure_code = proc_info[1] if len(proc_info) > 1 else None
                modifiers = proc_info[2:] if len(proc_info) > 2 else []
                units = parse_numeric(get_element(segment, 4))
                place_of_service = get_element(segment, 5)

                # Resolve diagnosis pointers
                dx_pointers = get_element(segment, 7, "")
                linked_diagnoses = [
                    claim.diagnosis_lookup[ptr]
                    for ptr in (dx_pointers.split(":") if dx_pointers else [])
                    if ptr in claim.diagnosis_lookup
                ]
            else:
                # Institutional service line
                proc_info = get_element(segment, 2, "").split(":")
                procedure_code = proc_info[1] if len(proc_info) > 1 else None
                modifiers = proc_info[2:] if len(proc_info) > 2 else []
                units = parse_numeric(get_element(segment, 5))

            # Get NDC and service date from related segments
            ndc_code, service_date = extract_service_line_details(segments, i)

            # Determine effective patient ID
            effective_patient_id = (
                hierarchy.patient_patient_id or hierarchy.subscriber_patient_id
            )

            # Create service record
            service = ServiceRecord(
                claim_id=claim.claim_id,
                procedure_code=procedure_code,
                linked_diagnoses=linked_diagnoses,
                claim_diagnoses=list(claim.diagnosis_lookup.values()),
                claim_type=claim_type,
                provider_taxonomy=claim.provider_taxonomy,
                rendering_provider_npi=claim.rendering_provider_npi,
                billing_provider_npi=hierarchy.billing_provider_npi,
                patient_id=effective_patient_id,
                facility_type_code=claim.facility_type_code,
                service_type_code=claim.service_type_code,
                date_of_service=service_date,
                place_of_service=place_of_service,
                units=units,
                modifiers=modifiers,
                ndc_code=ndc_code,
                allowed_amount=None,
            )
            services.append(service)

    return services


def parse_x12_837(content: str) -> List[ServiceRecord]:
    """
    Parse X12 837 claims and extract service-level data.

    Supports both 837 Professional (837P) and Institutional (837I) formats
    following the 5010 transaction standard.

    Args:
        content: Raw X12 837 file content

    Returns:
        List of ServiceRecord objects

    Raises:
        ValueError: If content is empty or format is invalid

    Example:
        >>> with open("claims.txt") as f:
        ...     content = f.read()
        >>> services = parse_x12_837(content)
        >>> for svc in services:
        ...     print(f"Claim {svc.claim_id}: {svc.procedure_code}")
    """
    if not content:
        raise ValueError("Input X12 837 data cannot be empty")

    # Parse segments
    segments = [
        seg.strip().split("*")
        for seg in content.split("~")
        if seg.strip()
    ]

    # Detect claim type from GS segment
    claim_type = None
    for segment in segments:
        if segment[0] == "GS" and len(segment) > 8:
            claim_type = TRANSACTION_TYPES.get(segment[8])
            break

    if not claim_type:
        raise ValueError("Invalid or unsupported 837 format")

    # Split into transactions and parse each
    transactions = split_into_transactions(segments)
    all_services = []

    for transaction_segments in transactions:
        services = parse_transaction_to_services(transaction_segments, claim_type)
        all_services.extend(services)

    return all_services


# Backwards compatibility alias
extract_sld_837 = parse_x12_837
