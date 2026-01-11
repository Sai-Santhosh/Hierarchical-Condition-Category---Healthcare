"""
Risk Score Calculation
======================

Main entry point for computing CMS HCC risk adjustment factor (RAF) scores.
"""

from typing import List, Dict, Tuple, Set, Optional, Union

from cms_hcc.schemas import (
    ModelType,
    RiskScore,
    Beneficiary,
    HCCCategory,
    CoefficientPrefix,
)
from cms_hcc.models.demographics import categorize_beneficiary
from cms_hcc.models.diagnosis import map_diagnoses_to_hcc
from cms_hcc.models.hierarchies import apply_hierarchy_rules
from cms_hcc.models.coefficients import apply_model_coefficients
from cms_hcc.models.interactions import compute_interactions
from cms_hcc.models.defaults import (
    get_default_diagnosis_mapping,
    get_default_hierarchy_rules,
    get_default_chronic_indicators,
    get_default_coefficients,
    get_default_labels,
)


def compute_risk_score(
    diagnosis_codes: List[str],
    model: ModelType = "CMS-HCC Model V28",
    age: Union[int, float] = 65,
    sex: str = "F",
    dual_status: str = "NA",
    original_entitlement: str = "0",
    current_entitlement: str = "0",
    is_new_enrollee: bool = False,
    is_snp_member: bool = False,
    is_low_income: bool = False,
    is_institutionalized: bool = False,
    months_since_transplant: int = None,
    diagnosis_mapping: Dict[Tuple[str, ModelType], Set[str]] = None,
    chronic_indicators: Dict[Tuple[str, ModelType], bool] = None,
    hierarchy_rules: Dict[Tuple[str, ModelType], Set[str]] = None,
    coefficient_values: Dict[Tuple[str, ModelType], float] = None,
    labels_mapping: Dict[Tuple[str, ModelType], str] = None,
    coefficient_prefix: Optional[CoefficientPrefix] = None,
    coding_intensity_adjustment: float = 0.0,
    normalization_factor: float = 1.0,
    frailty_adjustment: float = 0.0,
) -> RiskScore:
    """
    Compute CMS HCC risk adjustment factor (RAF) score.

    This function performs the complete RAF calculation:
    1. Categorize beneficiary demographics
    2. Map diagnosis codes to HCCs
    3. Apply hierarchy rules
    4. Calculate disease interactions
    5. Apply model coefficients
    6. Compute final scores

    Args:
        diagnosis_codes: List of ICD-10 diagnosis codes
        model: HCC model to use for calculation
        age: Beneficiary age in years
        sex: Beneficiary sex ('M' or 'F')
        dual_status: Dual eligibility code
        original_entitlement: Original reason for entitlement (OREC)
        current_entitlement: Current reason for entitlement (CREC)
        is_new_enrollee: Whether beneficiary is a new enrollee
        is_snp_member: Whether in a Special Needs Plan
        is_low_income: Whether low income (Part D)
        is_institutionalized: Whether long-term institutionalized
        months_since_transplant: Months since kidney transplant (ESRD)
        diagnosis_mapping: Custom ICD-10 to HCC mapping
        chronic_indicators: Custom chronic condition indicators
        hierarchy_rules: Custom hierarchy rules
        coefficient_values: Custom coefficients
        labels_mapping: Custom HCC labels
        coefficient_prefix: Manual coefficient prefix override
        coding_intensity_adjustment: MACI adjustment (0.0-1.0)
        normalization_factor: Normalization factor
        frailty_adjustment: Frailty score adjustment

    Returns:
        RiskScore with complete calculation results

    Raises:
        ValueError: If input parameters are invalid

    Example:
        >>> result = compute_risk_score(
        ...     diagnosis_codes=["E11.9", "I10"],
        ...     model="CMS-HCC Model V28",
        ...     age=70,
        ...     sex="M",
        ... )
        >>> print(f"Risk Score: {result.risk_score:.3f}")
    """
    # Input validation
    if not isinstance(age, (int, float)) or age < 0:
        raise ValueError("Age must be a non-negative number")

    if sex not in ["M", "F", "1", "2"]:
        raise ValueError("Sex must be 'M', 'F', '1', or '2'")

    # Determine model version
    if "RxHCC" in model:
        version = "V4"
    elif "HHS-HCC" in model:
        version = "V6"
    else:
        version = "V2"

    # Load default data if not provided
    if diagnosis_mapping is None:
        diagnosis_mapping = get_default_diagnosis_mapping()
    if chronic_indicators is None:
        chronic_indicators = get_default_chronic_indicators()
    if hierarchy_rules is None:
        hierarchy_rules = get_default_hierarchy_rules()
    if coefficient_values is None:
        coefficient_values = get_default_coefficients()
    if labels_mapping is None:
        labels_mapping = get_default_labels()

    # Step 1: Categorize demographics
    beneficiary = categorize_beneficiary(
        age=age,
        sex=sex,
        dual_status=dual_status,
        original_entitlement=original_entitlement,
        current_entitlement=current_entitlement,
        version=version,
        is_new_enrollee=is_new_enrollee,
        is_snp_member=is_snp_member,
        is_low_income=is_low_income,
        is_institutionalized=is_institutionalized,
        months_since_transplant=months_since_transplant,
        coefficient_prefix=coefficient_prefix,
    )

    # Step 2: Map diagnoses to HCCs
    hcc_to_diagnoses = map_diagnoses_to_hcc(
        diagnosis_codes=diagnosis_codes,
        model=model,
        diagnosis_mapping=diagnosis_mapping,
    )
    hcc_set = set(hcc_to_diagnoses.keys())

    # Step 3: Apply hierarchy rules
    hcc_set = apply_hierarchy_rules(
        hcc_set=hcc_set,
        model=model,
        hierarchy_rules=hierarchy_rules,
    )

    # Step 4: Compute interactions
    interactions = compute_interactions(
        beneficiary=beneficiary,
        hcc_set=hcc_set,
        model=model,
    )

    # Step 5: Apply coefficients (full calculation)
    coefficients = apply_model_coefficients(
        beneficiary=beneficiary,
        hcc_set=hcc_set,
        interactions=interactions,
        model=model,
        coefficient_values=coefficient_values,
        coefficient_prefix=coefficient_prefix,
    )

    # Step 5b: Calculate chronic-only coefficients
    hcc_chronic = {
        hcc for hcc in hcc_set
        if chronic_indicators.get((hcc, model), False)
    }
    interactions_chronic = compute_interactions(
        beneficiary=beneficiary,
        hcc_set=hcc_chronic,
        model=model,
    )

    # Demographic interactions only
    demographic_interactions = {
        k: v for k, v in interactions.items()
        if any(k.startswith(prefix) for prefix in 
               ("NMCAID_", "MCAID_", "LTI_", "OriginallyDisabled_"))
    }

    # Demographics-only coefficients
    coefficients_demographics = apply_model_coefficients(
        beneficiary=beneficiary,
        hcc_set=set(),
        interactions=demographic_interactions,
        model=model,
        coefficient_values=coefficient_values,
        coefficient_prefix=coefficient_prefix,
    )

    # Chronic-only coefficients
    coefficients_chronic = apply_model_coefficients(
        beneficiary=beneficiary,
        hcc_set=hcc_chronic,
        interactions=interactions_chronic,
        model=model,
        coefficient_values=coefficient_values,
        coefficient_prefix=coefficient_prefix,
    )

    # Step 6: Calculate final scores
    risk_score = sum(coefficients.values())
    demographic_score = sum(coefficients_demographics.values())
    chronic_score = sum(coefficients_chronic.values()) - demographic_score
    condition_score = risk_score - demographic_score
    payment_score = (
        risk_score * (1 - coding_intensity_adjustment) / normalization_factor
        + frailty_adjustment
    )

    # Build HCC details
    hcc_details = [
        HCCCategory(
            code=hcc,
            description=labels_mapping.get((hcc, model)),
            is_chronic=chronic_indicators.get((hcc, model), False),
            coefficient=coefficients.get(hcc),
        )
        for hcc in hcc_set
    ]

    return RiskScore(
        risk_score=risk_score,
        demographic_score=demographic_score,
        chronic_score=chronic_score,
        condition_score=condition_score,
        payment_score=payment_score,
        hcc_codes=list(hcc_set),
        hcc_details=hcc_details,
        diagnosis_to_hcc=hcc_to_diagnoses,
        applied_coefficients=coefficients,
        disease_interactions=interactions,
        beneficiary=beneficiary,
        model=model,
        model_version=version,
        input_diagnoses=diagnosis_codes,
    )


# Backwards compatibility alias
calculate_raf = compute_risk_score
