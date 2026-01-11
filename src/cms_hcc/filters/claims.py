"""
CMS Claims Filtering
====================

Applies CMS risk adjustment filtering rules to identify claims
eligible for HCC calculation.

Filtering Logic:
- Professional claims: Must have eligible CPT/HCPCS procedure code
- Inpatient claims (TOB 11X, 41X): All services eligible
- Outpatient claims (TOB 12X, 13X, etc.): Must have eligible procedure code

References:
- https://www.hhs.gov/guidance/sites/default/files/hhs-guidance-documents/2012181486-wq-092916_ra_webinar_slides_5cr_092816.pdf
- https://www.hhs.gov/guidance/sites/default/files/hhs-guidance-documents/FinalEncounterDataDiagnosisFilteringLogic.pdf
"""

from typing import List, Set

from cms_hcc.schemas import ServiceRecord
from cms_hcc.loaders import load_procedure_filter


# Default procedure codes - loaded at module level
_DEFAULT_PROCEDURE_CODES: Set[str] = None


def _get_default_procedure_codes() -> Set[str]:
    """Lazy load default procedure codes."""
    global _DEFAULT_PROCEDURE_CODES
    if _DEFAULT_PROCEDURE_CODES is None:
        _DEFAULT_PROCEDURE_CODES = load_procedure_filter("ra_eligible_cpt_hcpcs_2026.csv")
    return _DEFAULT_PROCEDURE_CODES


# Type of Bill codes for filtering
INPATIENT_TOB_CODES: Set[str] = {"11X", "41X"}
OUTPATIENT_TOB_CODES: Set[str] = {"12X", "13X", "43X", "71X", "73X", "76X", "77X", "85X", "87X"}


def filter_eligible_claims(
    service_records: List[ServiceRecord],
    eligible_procedure_codes: Set[str] = None,
    inpatient_tob: Set[str] = None,
    outpatient_tob: Set[str] = None,
) -> List[ServiceRecord]:
    """
    Filter service records to those eligible for risk adjustment.

    Applies CMS filtering rules based on claim type and procedure codes:
    - Professional claims: Filtered by eligible CPT/HCPCS codes
    - Inpatient facility claims: All diagnoses eligible
    - Outpatient facility claims: Filtered by eligible procedure codes

    Args:
        service_records: List of ServiceRecord objects to filter
        eligible_procedure_codes: Set of eligible CPT/HCPCS codes
        inpatient_tob: Set of inpatient Type of Bill patterns (e.g., "11X")
        outpatient_tob: Set of outpatient Type of Bill patterns

    Returns:
        List of ServiceRecord objects that pass CMS filtering rules

    Example:
        >>> services = extract_services(claim_data, format="837")
        >>> eligible = filter_eligible_claims(services)
        >>> print(f"{len(eligible)} of {len(services)} services eligible")
    """
    if eligible_procedure_codes is None:
        eligible_procedure_codes = _get_default_procedure_codes()

    if inpatient_tob is None:
        inpatient_tob = INPATIENT_TOB_CODES

    if outpatient_tob is None:
        outpatient_tob = OUTPATIENT_TOB_CODES

    filtered_records = []

    for record in service_records:
        # Build Type of Bill pattern
        facility_type = record.facility_type_code or "?"
        service_type = record.service_type_code or "?"
        tob_pattern = f"{facility_type}{service_type}X"

        if "?" in tob_pattern:
            # Professional claim - filter by procedure code
            if record.procedure_code in eligible_procedure_codes:
                filtered_records.append(record)

        elif tob_pattern in inpatient_tob:
            # Inpatient facility - all services eligible
            filtered_records.append(record)

        elif tob_pattern in outpatient_tob:
            # Outpatient facility - filter by procedure code
            if record.procedure_code in eligible_procedure_codes:
                filtered_records.append(record)

    return filtered_records


# Backwards compatibility alias
apply_filter = filter_eligible_claims
