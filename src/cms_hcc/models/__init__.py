"""
HCC Risk Adjustment Models
==========================

Core calculation modules for CMS HCC risk adjustment.

Components:
- scoring: Main RAF score calculation
- demographics: Beneficiary categorization
- diagnosis: ICD-10 to HCC mapping
- hierarchies: HCC hierarchy rules
- coefficients: Coefficient application
- interactions: Disease interaction calculations
"""

from cms_hcc.models.scoring import compute_risk_score
from cms_hcc.models.demographics import categorize_beneficiary
from cms_hcc.models.diagnosis import map_diagnoses_to_hcc
from cms_hcc.models.hierarchies import apply_hierarchy_rules
from cms_hcc.models.coefficients import apply_model_coefficients, get_coefficient_prefix
from cms_hcc.models.interactions import compute_interactions

# Backwards compatibility aliases
calculate_raf = compute_risk_score
categorize_demographics = categorize_beneficiary
apply_mapping = map_diagnoses_to_hcc
apply_hierarchies = apply_hierarchy_rules
apply_coefficients = apply_model_coefficients
get_coefficent_prefix = get_coefficient_prefix
apply_interactions = compute_interactions

__all__ = [
    # Primary API
    "compute_risk_score",
    "categorize_beneficiary",
    "map_diagnoses_to_hcc",
    "apply_hierarchy_rules",
    "apply_model_coefficients",
    "get_coefficient_prefix",
    "compute_interactions",
    # Backwards compatibility
    "calculate_raf",
    "categorize_demographics",
    "apply_mapping",
    "apply_hierarchies",
    "apply_coefficients",
    "get_coefficent_prefix",
    "apply_interactions",
]
