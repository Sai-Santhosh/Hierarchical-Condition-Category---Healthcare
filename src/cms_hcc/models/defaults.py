"""
Default Data File Loader
========================

Loads default CMS reference data files at module import time.
These defaults are used when custom data files are not provided.
"""

from typing import Dict, Set, Tuple
from cms_hcc.schemas import ModelType
from cms_hcc.loaders import (
    load_diagnosis_mapping,
    load_hierarchy_rules,
    load_chronic_indicators,
    load_coefficients,
    load_procedure_filter,
    load_labels,
)

# Module-level cache for lazy loading
_DEFAULTS_LOADED = False
_DIAGNOSIS_MAPPING = None
_HIERARCHY_RULES = None
_CHRONIC_INDICATORS = None
_COEFFICIENTS = None
_PROCEDURE_FILTER = None
_LABELS = None


def _load_defaults():
    """Load all default data files (lazy loading)."""
    global _DEFAULTS_LOADED
    global _DIAGNOSIS_MAPPING, _HIERARCHY_RULES, _CHRONIC_INDICATORS
    global _COEFFICIENTS, _PROCEDURE_FILTER, _LABELS

    if _DEFAULTS_LOADED:
        return

    _DIAGNOSIS_MAPPING = load_diagnosis_mapping("ra_dx_to_cc_2026.csv")
    _HIERARCHY_RULES = load_hierarchy_rules("ra_hierarchies_2026.csv")
    _CHRONIC_INDICATORS = load_chronic_indicators("hcc_is_chronic.csv")
    _COEFFICIENTS = load_coefficients("ra_coefficients_2026.csv")
    _PROCEDURE_FILTER = load_procedure_filter("ra_eligible_cpt_hcpcs_2026.csv")
    _LABELS = load_labels("ra_labels_2026.csv")
    _DEFAULTS_LOADED = True


def get_default_diagnosis_mapping() -> Dict[Tuple[str, ModelType], Set[str]]:
    """Get default ICD-10 to HCC mapping."""
    _load_defaults()
    return _DIAGNOSIS_MAPPING


def get_default_hierarchy_rules() -> Dict[Tuple[str, ModelType], Set[str]]:
    """Get default HCC hierarchy rules."""
    _load_defaults()
    return _HIERARCHY_RULES


def get_default_chronic_indicators() -> Dict[Tuple[str, ModelType], bool]:
    """Get default chronic condition indicators."""
    _load_defaults()
    return _CHRONIC_INDICATORS


def get_default_coefficients() -> Dict[Tuple[str, ModelType], float]:
    """Get default model coefficients."""
    _load_defaults()
    return _COEFFICIENTS


def get_default_procedure_filter() -> Set[str]:
    """Get default eligible procedure codes."""
    _load_defaults()
    return _PROCEDURE_FILTER


def get_default_labels() -> Dict[Tuple[str, ModelType], str]:
    """Get default HCC labels."""
    _load_defaults()
    return _LABELS


# =============================================================================
# Backwards Compatibility
# =============================================================================
# These are for direct imports in old code

dx_to_cc_default = property(lambda self: get_default_diagnosis_mapping())
hierarchies_default = property(lambda self: get_default_hierarchy_rules())
is_chronic_default = property(lambda self: get_default_chronic_indicators())
coefficients_default = property(lambda self: get_default_coefficients())
proc_filtering_default = property(lambda self: get_default_procedure_filter())
labels_default = property(lambda self: get_default_labels())
