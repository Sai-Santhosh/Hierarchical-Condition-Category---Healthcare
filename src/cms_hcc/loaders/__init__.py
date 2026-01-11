"""
Data Loaders
============

Utilities for loading CMS reference data files.

Supports:
- Bundled package data files
- Custom file paths (absolute or relative)
- Automatic file resolution

All loaders support the following path resolution priority:
1. Absolute paths (used as-is)
2. Relative to current working directory
3. Bundled package data files
"""

from cms_hcc.loaders.files import (
    resolve_data_file,
    load_procedure_filter,
    load_diagnosis_mapping,
    load_hierarchy_rules,
    load_chronic_indicators,
    load_coefficients,
    load_labels,
    load_race_ethnicity,
)

# Backwards compatibility aliases
load_proc_filtering = load_procedure_filter
load_dx_to_cc_mapping = load_diagnosis_mapping
load_hierarchies = load_hierarchy_rules
load_is_chronic = load_chronic_indicators

__all__ = [
    "resolve_data_file",
    "load_procedure_filter",
    "load_diagnosis_mapping",
    "load_hierarchy_rules",
    "load_chronic_indicators",
    "load_coefficients",
    "load_labels",
    "load_race_ethnicity",
    # Backwards compatibility
    "load_proc_filtering",
    "load_dx_to_cc_mapping",
    "load_hierarchies",
    "load_is_chronic",
]
