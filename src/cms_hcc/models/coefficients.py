"""
Coefficient Application
=======================

Applies risk adjustment coefficients based on beneficiary demographics,
HCC codes, and disease interactions.
"""

from typing import Dict, Tuple, Optional, Set

from cms_hcc.schemas import ModelType, Beneficiary, CoefficientPrefix


def get_coefficient_prefix(
    beneficiary: Beneficiary,
    model: ModelType = "CMS-HCC Model V28",
) -> str:
    """
    Determine coefficient prefix based on beneficiary demographics.

    The prefix determines which set of coefficients to use based on
    the beneficiary's enrollment status, dual eligibility, etc.

    Args:
        beneficiary: Beneficiary demographics
        model: HCC model being used

    Returns:
        Coefficient prefix string (e.g., "CNA_", "DI_", "NE_")
    """
    # ESRD Model
    if "ESRD" in model:
        if beneficiary.has_esrd:
            if beneficiary.months_since_transplant is not None:
                # Functioning graft
                if beneficiary.is_institutionalized:
                    return "GI_"
                if beneficiary.is_new_enrollee:
                    return "GNE_"

                # Community functioning graft
                prefix = "G"
                prefix += "F" if beneficiary.is_full_dual else "NP"
                prefix += "A" if beneficiary.age >= 65 else "N"
                return prefix + "_"

            # Dialysis
            return "DNE_" if beneficiary.is_new_enrollee else "DI_"

        # Transplant
        if beneficiary.months_since_transplant in [1, 2, 3]:
            return f"TRANSPLANT_KIDNEY_ONLY_{beneficiary.months_since_transplant}M"

    # RxHCC Model
    elif "RxHCC" in model:
        if beneficiary.is_institutionalized:
            return "Rx_NE_LTI_" if beneficiary.is_new_enrollee else "Rx_CE_LTI_"

        if beneficiary.is_new_enrollee:
            return "Rx_NE_Lo_" if beneficiary.is_low_income else "Rx_NE_NoLo_"

        # Community
        prefix = "Rx_CE_"
        prefix += "Low" if beneficiary.is_low_income else "NoLow"
        prefix += "Aged" if beneficiary.age >= 65 else "NoAged"
        return prefix + "_"

    # CMS-HCC Model (default)
    if beneficiary.is_institutionalized:
        return "INS_"

    if beneficiary.is_new_enrollee:
        return "SNPNE_" if beneficiary.is_snp_member else "NE_"

    # Community
    prefix = "C"
    prefix += "F" if beneficiary.is_full_dual else ("P" if beneficiary.is_partial_dual else "N")
    prefix += "A" if beneficiary.age >= 65 else "D"
    return prefix + "_"


def apply_model_coefficients(
    beneficiary: Beneficiary,
    hcc_set: Set[str],
    interactions: dict,
    model: ModelType,
    coefficient_values: Dict[Tuple[str, ModelType], float],
    coefficient_prefix: Optional[CoefficientPrefix] = None,
) -> dict:
    """
    Apply risk adjustment coefficients to HCCs and interactions.

    Looks up coefficient values for the beneficiary's demographic category,
    each active HCC, and each active interaction.

    Args:
        beneficiary: Beneficiary demographics
        hcc_set: Set of active HCC codes
        interactions: Dict of interaction variables and values
        model: HCC model being used
        coefficient_values: Coefficient lookup dictionary
        coefficient_prefix: Optional manual prefix override

    Returns:
        Dict mapping variable names to coefficient values

    Example:
        >>> coeffs = apply_model_coefficients(
        ...     beneficiary, {"38", "85"}, interactions,
        ...     "CMS-HCC Model V28", coefficient_values,
        ... )
        >>> total_score = sum(coeffs.values())
    """
    # Get prefix (use override if provided)
    prefix = (
        coefficient_prefix
        if coefficient_prefix is not None
        else get_coefficient_prefix(beneficiary, model)
    )

    output = {}

    # Demographic coefficient
    if beneficiary.demographic_category:
        demo_key = (f"{prefix}{beneficiary.demographic_category}".lower(), model)
        if demo_key in coefficient_values:
            output[beneficiary.demographic_category] = coefficient_values[demo_key]

    # HCC coefficients
    for hcc in hcc_set:
        hcc_key = (f"{prefix}HCC{hcc}".lower(), model)
        if hcc_key in coefficient_values:
            output[hcc] = coefficient_values[hcc_key]

    # Interaction coefficients
    for interaction_name, interaction_value in interactions.items():
        if interaction_value < 1:
            continue

        interaction_key = (f"{prefix}{interaction_name}".lower(), model)
        if interaction_key in coefficient_values:
            output[interaction_name] = coefficient_values[interaction_key]

    return output


# Backwards compatibility aliases
get_coefficent_prefix = get_coefficient_prefix  # Note: preserves original typo
apply_coefficients = apply_model_coefficients
