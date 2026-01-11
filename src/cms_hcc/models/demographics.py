"""
Beneficiary Demographics Categorization
========================================

Categorizes beneficiary demographics for risk adjustment coefficient selection.
"""

from typing import Union, Optional

from cms_hcc.schemas import Beneficiary, CoefficientPrefix
from cms_hcc.constants import (
    FULL_BENEFIT_DUAL_CODES,
    PARTIAL_BENEFIT_DUAL_CODES,
    OREC_ESRD_CODES,
    CREC_ESRD_CODES,
    ESRD_PREFIXES,
    NEW_ENROLLEE_PREFIXES,
    COMMUNITY_PREFIXES,
    INSTITUTIONAL_PREFIXES,
    FULL_BENEFIT_DUAL_PREFIXES,
    PARTIAL_BENEFIT_DUAL_PREFIXES,
    NON_DUAL_PREFIXES,
)


def categorize_beneficiary(
    age: Union[int, float],
    sex: str,
    dual_status: str = None,
    original_entitlement: str = None,
    current_entitlement: str = None,
    version: str = "V2",
    is_new_enrollee: bool = False,
    is_snp_member: bool = False,
    is_low_income: bool = False,
    is_institutionalized: bool = False,
    months_since_transplant: int = None,
    coefficient_prefix: Optional[CoefficientPrefix] = None,
) -> Beneficiary:
    """
    Categorize beneficiary demographics for risk adjustment.

    Determines the appropriate demographic category (age-sex combination)
    and other derived fields used for coefficient selection.

    Args:
        age: Beneficiary age (will be floored to integer)
        sex: Sex ('M', 'F', '1', or '2')
        dual_status: Dual eligibility code ('00'-'10')
        original_entitlement: OREC code ('0'-'3')
        current_entitlement: CREC code ('0'-'3')
        version: Categorization version ('V2', 'V4', 'V6')
        is_new_enrollee: New enrollee flag
        is_snp_member: SNP member flag
        is_low_income: Low income flag (RxHCC)
        is_institutionalized: LTI flag
        months_since_transplant: Months since transplant (ESRD)
        coefficient_prefix: Manual prefix override

    Returns:
        Beneficiary with computed category and derived fields

    Raises:
        ValueError: If age or sex is invalid
    """
    # Validate inputs
    if not isinstance(age, (int, float)):
        raise ValueError("Age must be a number")
    if age < 0:
        raise ValueError("Age must be non-negative")

    # Floor age to integer
    age = int(age)
    is_under_65 = age <= 64

    # Standardize sex
    if sex in ("M", "1"):
        std_sex = "1"
        v6_sex = "M"
    elif sex in ("F", "2"):
        std_sex = "2"
        v6_sex = "F"
    else:
        raise ValueError("Sex must be 'M', 'F', '1', or '2'")

    # Determine disability status
    # DISABL = (&AGEF < 65 & &OREC ne "0")
    # ORIGDS = (&OREC = '1') * (DISABL = 0)
    is_currently_disabled = age < 65 and (original_entitlement is not None and original_entitlement != "0")
    was_originally_disabled = (original_entitlement == "1") and not is_currently_disabled

    # Dual eligibility flags
    is_full_dual = dual_status in FULL_BENEFIT_DUAL_CODES
    is_partial_dual = dual_status in PARTIAL_BENEFIT_DUAL_CODES

    # ESRD detection from OREC/CREC
    has_esrd = (
        original_entitlement in OREC_ESRD_CODES
        or (current_entitlement in CREC_ESRD_CODES if current_entitlement else False)
    )

    # Override flags based on coefficient_prefix
    if coefficient_prefix:
        if coefficient_prefix in ESRD_PREFIXES:
            has_esrd = True

        if coefficient_prefix in NEW_ENROLLEE_PREFIXES:
            is_new_enrollee = True
        elif coefficient_prefix in COMMUNITY_PREFIXES or coefficient_prefix in INSTITUTIONAL_PREFIXES:
            is_new_enrollee = False

        if coefficient_prefix in FULL_BENEFIT_DUAL_PREFIXES:
            is_full_dual = True
            is_partial_dual = False
        elif coefficient_prefix in PARTIAL_BENEFIT_DUAL_PREFIXES:
            is_full_dual = False
            is_partial_dual = True
        elif coefficient_prefix in NON_DUAL_PREFIXES:
            is_full_dual = False
            is_partial_dual = False

        if coefficient_prefix in INSTITUTIONAL_PREFIXES:
            is_institutionalized = True

    # Build result dict
    result = {
        "age": age,
        "sex": std_sex if version in ("V2", "V4") else v6_sex,
        "dual_status": dual_status,
        "original_entitlement": original_entitlement,
        "current_entitlement": current_entitlement,
        "version": version,
        "is_new_enrollee": is_new_enrollee,
        "is_snp_member": is_snp_member,
        "is_low_income": is_low_income,
        "is_institutionalized": is_institutionalized,
        "months_since_transplant": months_since_transplant,
        "is_under_65": is_under_65,
        "was_originally_disabled": was_originally_disabled,
        "is_currently_disabled": is_currently_disabled,
        "has_esrd": has_esrd,
        "is_full_dual": is_full_dual,
        "is_partial_dual": is_partial_dual,
    }

    # Determine age-sex category
    if version == "V6":
        # ACA Population
        age_ranges = [
            (0, 0, "0_0"), (1, 1, "1_1"), (2, 4, "2_4"), (5, 9, "5_9"),
            (10, 14, "10_14"), (15, 20, "15_20"), (21, 24, "21_24"),
            (25, 29, "25_29"), (30, 34, "30_34"), (35, 39, "35_39"),
            (40, 44, "40_44"), (45, 49, "45_49"), (50, 54, "50_54"),
            (55, 59, "55_59"), (60, float("inf"), "60_GT"),
        ]
        for low, high, label in age_ranges:
            if low <= age <= high:
                result["demographic_category"] = f"{v6_sex}AGE_LAST_{label}"
                break

    elif version in ("V2", "V4"):
        # Medicare Population
        if original_entitlement is None or original_entitlement == "":
            original_entitlement = "0"

        # Prefix based on sex and new enrollee status
        if is_new_enrollee:
            prefix = "NEF" if std_sex == "2" else "NEM"
        else:
            prefix = "F" if std_sex == "2" else "M"

        # New enrollee categorization (detailed 65-69)
        if is_new_enrollee and not has_esrd:
            if age <= 34:
                category = f"{prefix}0_34"
            elif 34 < age <= 44:
                category = f"{prefix}35_44"
            elif 44 < age <= 54:
                category = f"{prefix}45_54"
            elif 54 < age <= 59:
                category = f"{prefix}55_59"
            elif (59 < age <= 63) or (age == 64 and original_entitlement != "0"):
                category = f"{prefix}60_64"
            elif (age == 64 and original_entitlement == "0") or age == 65:
                category = f"{prefix}65"
            elif age == 66:
                category = f"{prefix}66"
            elif age == 67:
                category = f"{prefix}67"
            elif age == 68:
                category = f"{prefix}68"
            elif age == 69:
                category = f"{prefix}69"
            elif 69 < age <= 74:
                category = f"{prefix}70_74"
            elif 74 < age <= 79:
                category = f"{prefix}75_79"
            elif 79 < age <= 84:
                category = f"{prefix}80_84"
            elif 84 < age <= 89:
                category = f"{prefix}85_89"
            elif 89 < age <= 94:
                category = f"{prefix}90_94"
            else:
                category = f"{prefix}95_GT"
        else:
            # Standard categorization (grouped 65-69)
            age_ranges = [
                (0, 34, "0_34"), (34, 44, "35_44"), (44, 54, "45_54"),
                (54, 59, "55_59"), (59, 64, "60_64"), (64, 69, "65_69"),
                (69, 74, "70_74"), (74, 79, "75_79"), (79, 84, "80_84"),
                (84, 89, "85_89"), (89, 94, "90_94"), (94, float("inf"), "95_GT"),
            ]
            for low, high, suffix in age_ranges:
                if low < age <= high:
                    category = f"{prefix}{suffix}"
                    break
            else:
                raise ValueError(f"Unable to categorize age: {age}")

        result["demographic_category"] = category

    else:
        raise ValueError("Version must be 'V2', 'V4', or 'V6'")

    return Beneficiary(**result)


# Backwards compatibility alias
categorize_demographics = categorize_beneficiary
