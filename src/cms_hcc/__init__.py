"""
CMS-HCC Risk Adjustment Calculator
===================================

A production-grade Python library for calculating CMS Hierarchical Condition Category
(HCC) risk adjustment scores from healthcare claims data.

Supported Data Sources:
- FHIR ExplanationOfBenefit resources (CMS Blue Button 2.0 / BCDA API)
- X12 837 Professional and Institutional claims
- X12 834 Benefit Enrollment files
- Direct ICD-10 diagnosis codes

Supported Models:
- CMS-HCC Model V22, V24, V28
- CMS-HCC ESRD Model V21, V24
- RxHCC Model V08

Example:
    >>> from cms_hcc import RiskCalculator, Demographics
    >>> calculator = RiskCalculator()
    >>> demographics = Demographics(age=67, sex="F")
    >>> result = calculator.calculate_from_diagnoses(["E11.9", "I10"], demographics)
    >>> print(f"Risk Score: {result.risk_score:.3f}")
"""

__version__ = "1.0.0"
__author__ = "Sai Santhosh V C"
__license__ = "MIT"

# =============================================================================
# Core Calculator
# =============================================================================
from cms_hcc.calculator import RiskCalculator

# =============================================================================
# Data Models (Schemas)
# =============================================================================
from cms_hcc.schemas import (
    Demographics,
    ServiceLineData,
    RiskAdjustmentResult,
    HccDetail,
    EnrollmentRecord,
    HealthPlanCoveragePeriod,
    ModelType,
    PrefixOverride,
)

# =============================================================================
# Extractors
# =============================================================================
from cms_hcc.extractors.unified import (
    extract_service_data,
    extract_service_data_list,
)
from cms_hcc.extractors.x12_834 import (
    parse_x12_834_enrollment,
    convert_enrollment_to_demographics,
    check_medicaid_loss,
    get_medicaid_status_summary,
)

# =============================================================================
# Filters
# =============================================================================
from cms_hcc.filters.claims import apply_claim_filters

# =============================================================================
# Direct Calculation
# =============================================================================
from cms_hcc.models.scoring import calculate_risk_score

# =============================================================================
# Sample Data
# =============================================================================
from cms_hcc.samples import (
    SampleDataManager,
    get_fhir_eob_sample,
    get_fhir_eob_sample_list,
    get_x12_837_sample,
    get_x12_837_sample_list,
    get_x12_834_sample,
    list_all_samples,
)

# =============================================================================
# Public API
# =============================================================================
__all__ = [
    # Version info
    "__version__",
    "__author__",
    "__license__",
    # Core calculator
    "RiskCalculator",
    # Data models
    "Demographics",
    "ServiceLineData",
    "RiskAdjustmentResult",
    "HccDetail",
    "EnrollmentRecord",
    "HealthPlanCoveragePeriod",
    "ModelType",
    "PrefixOverride",
    # Extractors
    "extract_service_data",
    "extract_service_data_list",
    "parse_x12_834_enrollment",
    "convert_enrollment_to_demographics",
    # Filters
    "apply_claim_filters",
    # Direct calculation
    "calculate_risk_score",
    # Enrollment utilities
    "check_medicaid_loss",
    "get_medicaid_status_summary",
    # Sample data
    "SampleDataManager",
    "get_fhir_eob_sample",
    "get_fhir_eob_sample_list",
    "get_x12_837_sample",
    "get_x12_837_sample_list",
    "get_x12_834_sample",
    "list_all_samples",
]
