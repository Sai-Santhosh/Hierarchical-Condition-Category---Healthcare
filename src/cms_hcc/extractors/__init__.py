"""
Data Extractors
===============

Modules for extracting service-level data from various healthcare data formats.

Supported Formats:
- FHIR ExplanationOfBenefit resources
- X12 837 Professional and Institutional claims
- X12 834 Benefit Enrollment files

Example:
    >>> from cms_hcc.extractors import extract_services, parse_x12_837
    >>> services = extract_services(x12_data, format="837")
    >>> enrollment = parse_x12_834(enrollment_data)
"""

from cms_hcc.extractors.fhir import parse_fhir_eob
from cms_hcc.extractors.x12_837 import parse_x12_837
from cms_hcc.extractors.x12_834 import (
    parse_x12_834,
    convert_enrollment_to_beneficiary,
    check_medicaid_loss,
    get_medicaid_status,
)
from cms_hcc.extractors.unified import extract_services, extract_services_batch


# Backwards compatibility aliases
extract_sld = extract_services
extract_sld_list = extract_services_batch
extract_sld_fhir = parse_fhir_eob
extract_sld_837 = parse_x12_837
extract_enrollment_834 = parse_x12_834
enrollment_to_demographics = convert_enrollment_to_beneficiary
is_losing_medicaid = check_medicaid_loss
medicaid_status_summary = get_medicaid_status


__all__ = [
    # Primary API
    "extract_services",
    "extract_services_batch",
    "parse_fhir_eob",
    "parse_x12_837",
    "parse_x12_834",
    "convert_enrollment_to_beneficiary",
    "check_medicaid_loss",
    "get_medicaid_status",
    # Backwards compatibility
    "extract_sld",
    "extract_sld_list",
    "extract_sld_fhir",
    "extract_sld_837",
    "extract_enrollment_834",
    "enrollment_to_demographics",
    "is_losing_medicaid",
    "medicaid_status_summary",
]
