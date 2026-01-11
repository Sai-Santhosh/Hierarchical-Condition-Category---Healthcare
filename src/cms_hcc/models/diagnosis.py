"""
Diagnosis to HCC Mapping
========================

Maps ICD-10 diagnosis codes to HCC categories.
"""

from typing import List, Dict, Set, Tuple, Optional

from cms_hcc.schemas import ModelType


def get_hcc_codes(
    diagnosis_code: str,
    model: ModelType,
    diagnosis_mapping: Dict[Tuple[str, ModelType], Set[str]],
) -> Optional[Set[str]]:
    """
    Get HCC codes for a single diagnosis code.

    Args:
        diagnosis_code: ICD-10 diagnosis code
        model: HCC model to use
        diagnosis_mapping: Mapping dictionary

    Returns:
        Set of HCC codes if found, None otherwise
    """
    return diagnosis_mapping.get((diagnosis_code, model))


def map_diagnoses_to_hcc(
    diagnosis_codes: List[str],
    model: ModelType,
    diagnosis_mapping: Dict[Tuple[str, ModelType], Set[str]],
) -> Dict[str, Set[str]]:
    """
    Map ICD-10 diagnosis codes to HCC categories.

    Args:
        diagnosis_codes: List of ICD-10 diagnosis codes
        model: HCC model to use for mapping
        diagnosis_mapping: Mapping dictionary

    Returns:
        Dict mapping HCC codes to sets of diagnosis codes

    Example:
        >>> mapping = map_diagnoses_to_hcc(
        ...     ["E11.9", "I10"],
        ...     "CMS-HCC Model V28",
        ...     diagnosis_mapping,
        ... )
        >>> print(mapping)
        {"38": {"E119"}, "226": {"I10"}}
    """
    hcc_to_diagnoses: Dict[str, Set[str]] = {}

    for dx in set(diagnosis_codes):
        # Normalize: uppercase, remove decimal point
        dx_normalized = dx.upper().replace(".", "")
        hcc_codes = get_hcc_codes(dx_normalized, model, diagnosis_mapping)

        if hcc_codes is not None:
            for hcc in hcc_codes:
                if hcc not in hcc_to_diagnoses:
                    hcc_to_diagnoses[hcc] = set()
                hcc_to_diagnoses[hcc].add(dx_normalized)

    return hcc_to_diagnoses


# Backwards compatibility aliases
get_cc = get_hcc_codes
apply_mapping = map_diagnoses_to_hcc
