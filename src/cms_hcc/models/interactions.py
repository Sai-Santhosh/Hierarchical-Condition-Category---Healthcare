"""
Disease Interaction Calculations
================================

Calculates disease interaction variables used in HCC risk adjustment.
Interactions capture comorbidity effects that modify risk scores.
"""

from typing import Optional, List, Set, Dict

from cms_hcc.schemas import Beneficiary, ModelType


def has_any_hcc(hcc_list: List[str], hcc_set: Set[str]) -> int:
    """Return 1 if any HCC in the list is present, 0 otherwise."""
    return int(bool(set(hcc_list) & hcc_set))


def create_demographic_interactions(beneficiary: Beneficiary) -> dict:
    """Create demographic-based interaction variables."""
    interactions = {}

    is_female = beneficiary.sex in ("F", "2")
    is_male = beneficiary.sex in ("M", "1")
    is_aged = not beneficiary.is_under_65

    # Original Disability interactions
    if is_aged:
        interactions["OriginallyDisabled_Female"] = (
            int(beneficiary.was_originally_disabled) * int(is_female)
        )
        interactions["OriginallyDisabled_Male"] = (
            int(beneficiary.was_originally_disabled) * int(is_male)
        )
    else:
        interactions["OriginallyDisabled_Female"] = 0
        interactions["OriginallyDisabled_Male"] = 0

    # LTI interactions (ESRD models)
    if beneficiary.is_institutionalized:
        interactions["LTI_Aged"] = int(is_aged)
        interactions["LTI_NonAged"] = int(not is_aged)
    else:
        interactions["LTI_Aged"] = 0
        interactions["LTI_NonAged"] = 0

    # New enrollee Medicaid interactions
    is_new_enrollee_mcaid = (
        beneficiary.is_new_enrollee
        and beneficiary.dual_status in {"01", "02", "03", "04", "05", "06", "08"}
    )
    ne_origds = int(
        beneficiary.age >= 65
        and beneficiary.original_entitlement is not None
        and beneficiary.original_entitlement == "1"
    )

    category = beneficiary.demographic_category or ""

    # Four mutually exclusive groups
    interactions.update({
        f"NMCAID_NORIGDIS_{category}": int(not is_new_enrollee_mcaid and not ne_origds),
        f"MCAID_NORIGDIS_{category}": int(is_new_enrollee_mcaid and not ne_origds),
        f"NMCAID_ORIGDIS_{category}": int(not is_new_enrollee_mcaid and ne_origds),
        f"MCAID_ORIGDIS_{category}": int(is_new_enrollee_mcaid and ne_origds),
        f"FBD_NORIGDIS_{category}": int(beneficiary.is_full_dual and not ne_origds),
        f"FBD_ORIGDIS_{category}": int(beneficiary.is_full_dual and ne_origds),
        f"ND_PBD_NORIGDIS_{category}": int(not beneficiary.is_full_dual and not ne_origds),
        f"ND_PBD_ORIGDIS_{category}": int(not beneficiary.is_full_dual and ne_origds),
    })

    # Return only non-zero interactions
    return {k: v for k, v in interactions.items() if v > 0}


def create_dual_interactions(beneficiary: Beneficiary) -> dict:
    """Create dual status interaction variables."""
    interactions = {}

    is_female = beneficiary.sex in ("F", "2")
    is_male = beneficiary.sex in ("M", "1")
    is_aged = not beneficiary.is_under_65

    if beneficiary.is_full_dual:
        interactions.update({
            "FBDual_Female_Aged": int(is_female) * int(is_aged),
            "FBDual_Female_NonAged": int(is_female) * int(not is_aged),
            "FBDual_Male_Aged": int(is_male) * int(is_aged),
            "FBDual_Male_NonAged": int(is_male) * int(not is_aged),
        })

    if beneficiary.is_partial_dual:
        interactions.update({
            "PBDual_Female_Aged": int(is_female) * int(is_aged),
            "PBDual_Female_NonAged": int(is_female) * int(not is_aged),
            "PBDual_Male_Aged": int(is_male) * int(is_aged),
            "PBDual_Male_NonAged": int(is_male) * int(not is_aged),
        })

    return interactions


def create_hcc_count_interactions(hcc_set: Set[str]) -> Dict:
    """Create HCC count variables (D1-D10P)."""
    counts = {}
    hcc_count = len(hcc_set)

    for i in range(1, 10):
        counts[f"D{i}"] = int(hcc_count == i)
    counts["D10P"] = int(hcc_count >= 10)

    return {k: v for k, v in counts.items() if v > 0}


def get_diagnostic_categories(model: ModelType, hcc_set: Set[str]) -> Dict:
    """Create disease category flags based on model version."""
    categories = {}

    if model == "CMS-HCC Model V28":
        categories = {
            "CANCER_V28": has_any_hcc(["17", "18", "19", "20", "21", "22", "23"], hcc_set),
            "DIABETES_V28": has_any_hcc(["35", "36", "37", "38"], hcc_set),
            "CARD_RESP_FAIL_V28": has_any_hcc(["211", "212", "213"], hcc_set),
            "HF_V28": has_any_hcc(["221", "222", "223", "224", "225", "226"], hcc_set),
            "CHR_LUNG_V28": has_any_hcc(["276", "277", "278", "279", "280"], hcc_set),
            "KIDNEY_V28": has_any_hcc(["326", "327", "328", "329"], hcc_set),
            "SEPSIS_V28": int("2" in hcc_set),
            "gSubUseDisorder_V28": has_any_hcc(["135", "136", "137", "138", "139"], hcc_set),
            "gPsychiatric_V28": has_any_hcc(["151", "152", "153", "154", "155"], hcc_set),
            "NEURO_V28": has_any_hcc(
                ["180", "181", "182", "190", "191", "192", "195", "196", "198", "199"], hcc_set
            ),
            "ULCER_V28": has_any_hcc(["379", "380", "381", "382"], hcc_set),
        }

    elif model == "CMS-HCC Model V24":
        categories = {
            "CANCER": has_any_hcc(["8", "9", "10", "11", "12"], hcc_set),
            "DIABETES": has_any_hcc(["17", "18", "19"], hcc_set),
            "CARD_RESP_FAIL": has_any_hcc(["82", "83", "84"], hcc_set),
            "CHF": int("85" in hcc_set),
            "gCopdCF": has_any_hcc(["110", "111", "112"], hcc_set),
            "RENAL_V24": has_any_hcc(["134", "135", "136", "137", "138"], hcc_set),
            "SEPSIS": int("2" in hcc_set),
            "gSubstanceUseDisorder_V24": has_any_hcc(["54", "55", "56"], hcc_set),
            "gPsychiatric_V24": has_any_hcc(["57", "58", "59", "60"], hcc_set),
            "PRESSURE_ULCER": has_any_hcc(["157", "158", "159"], hcc_set),
        }

    elif model == "CMS-HCC Model V22":
        categories = {
            "CANCER": has_any_hcc(["8", "9", "10", "11", "12"], hcc_set),
            "DIABETES": has_any_hcc(["17", "18", "19"], hcc_set),
            "CARD_RESP_FAIL": has_any_hcc(["82", "83", "84"], hcc_set),
            "CHF": int("85" in hcc_set),
            "gCopdCF": has_any_hcc(["110", "111", "112"], hcc_set),
            "RENAL": has_any_hcc(["134", "135", "136", "137"], hcc_set),
            "SEPSIS": int("2" in hcc_set),
            "gSubstanceUseDisorder": has_any_hcc(["54", "55"], hcc_set),
            "gPsychiatric": has_any_hcc(["57", "58"], hcc_set),
            "PRESSURE_ULCER": has_any_hcc(["157", "158"], hcc_set),
        }

    elif model == "CMS-HCC ESRD Model V24":
        categories = {
            "CANCER": has_any_hcc(["8", "9", "10", "11", "12"], hcc_set),
            "DIABETES": has_any_hcc(["17", "18", "19"], hcc_set),
            "CARD_RESP_FAIL": has_any_hcc(["82", "83", "84"], hcc_set),
            "CHF": int("85" in hcc_set),
            "gCopdCF": has_any_hcc(["110", "111", "112"], hcc_set),
            "RENAL_V24": has_any_hcc(["134", "135", "136", "137", "138"], hcc_set),
            "SEPSIS": int("2" in hcc_set),
            "PRESSURE_ULCER": has_any_hcc(["157", "158", "159", "160"], hcc_set),
            "gSubstanceUseDisorder_V24": has_any_hcc(["54", "55", "56"], hcc_set),
            "gPsychiatric_V24": has_any_hcc(["57", "58", "59", "60"], hcc_set),
        }

    elif model == "CMS-HCC ESRD Model V21":
        categories = {
            "CANCER": has_any_hcc(["8", "9", "10", "11", "12"], hcc_set),
            "DIABETES": has_any_hcc(["17", "18", "19"], hcc_set),
            "IMMUNE": int("47" in hcc_set),
            "CARD_RESP_FAIL": has_any_hcc(["82", "83", "84"], hcc_set),
            "CHF": int("85" in hcc_set),
            "COPD": has_any_hcc(["110", "111"], hcc_set),
            "RENAL": has_any_hcc(
                ["134", "135", "136", "137", "138", "139", "140", "141"], hcc_set
            ),
            "COMPL": int("176" in hcc_set),
            "SEPSIS": int("2" in hcc_set),
            "PRESSURE_ULCER": has_any_hcc(["157", "158", "159", "160"], hcc_set),
        }

    return categories


def create_disease_interactions(
    model: ModelType,
    diagnostic_cats: dict,
    beneficiary: Optional[Beneficiary],
    hcc_set: Optional[set],
) -> dict:
    """Create disease interaction variables based on model version."""
    interactions = {}

    if model == "CMS-HCC Model V28":
        interactions.update({
            "DIABETES_HF_V28": diagnostic_cats["DIABETES_V28"] * diagnostic_cats["HF_V28"],
            "HF_CHR_LUNG_V28": diagnostic_cats["HF_V28"] * diagnostic_cats["CHR_LUNG_V28"],
            "HF_KIDNEY_V28": diagnostic_cats["HF_V28"] * diagnostic_cats["KIDNEY_V28"],
            "CHR_LUNG_CARD_RESP_FAIL_V28": (
                diagnostic_cats["CHR_LUNG_V28"] * diagnostic_cats["CARD_RESP_FAIL_V28"]
            ),
            "HF_HCC238_V28": diagnostic_cats["HF_V28"] * int("238" in hcc_set),
            "gSubUseDisorder_gPsych_V28": (
                diagnostic_cats["gSubUseDisorder_V28"] * diagnostic_cats["gPsychiatric_V28"]
            ),
            "DISABLED_CANCER_V28": beneficiary.is_currently_disabled * diagnostic_cats["CANCER_V28"],
            "DISABLED_NEURO_V28": beneficiary.is_currently_disabled * diagnostic_cats["NEURO_V28"],
            "DISABLED_HF_V28": beneficiary.is_currently_disabled * diagnostic_cats["HF_V28"],
            "DISABLED_CHR_LUNG_V28": beneficiary.is_currently_disabled * diagnostic_cats["CHR_LUNG_V28"],
            "DISABLED_ULCER_V28": beneficiary.is_currently_disabled * diagnostic_cats["ULCER_V28"],
        })

    elif model == "CMS-HCC Model V24":
        interactions.update({
            "HCC47_gCancer": int("47" in hcc_set) * diagnostic_cats["CANCER"],
            "DIABETES_CHF": diagnostic_cats["DIABETES"] * diagnostic_cats["CHF"],
            "CHF_gCopdCF": diagnostic_cats["CHF"] * diagnostic_cats["gCopdCF"],
            "HCC85_gRenal_V24": diagnostic_cats["CHF"] * diagnostic_cats["RENAL_V24"],
            "gCopdCF_CARD_RESP_FAIL": diagnostic_cats["gCopdCF"] * diagnostic_cats["CARD_RESP_FAIL"],
            "HCC85_HCC96": int("85" in hcc_set) * int("96" in hcc_set),
            "gSubstanceAbuse_gPsych": (
                diagnostic_cats["gSubstanceUseDisorder_V24"] * diagnostic_cats["gPsychiatric_V24"]
            ),
            "SEPSIS_PRESSURE_ULCER": diagnostic_cats["SEPSIS"] * diagnostic_cats["PRESSURE_ULCER"],
            "SEPSIS_ARTIF_OPENINGS": diagnostic_cats["SEPSIS"] * int("188" in hcc_set),
            "ART_OPENINGS_PRESS_ULCER": int("188" in hcc_set) * diagnostic_cats["PRESSURE_ULCER"],
            "gCopdCF_ASP_SPEC_B_PNEUM": diagnostic_cats["gCopdCF"] * int("114" in hcc_set),
            "ASP_SPEC_B_PNEUM_PRES_ULC": int("114" in hcc_set) * diagnostic_cats["PRESSURE_ULCER"],
            "SEPSIS_ASP_SPEC_BACT_PNEUM": diagnostic_cats["SEPSIS"] * int("114" in hcc_set),
            "SCHIZOPHRENIA_gCopdCF": int("57" in hcc_set) * diagnostic_cats["gCopdCF"],
            "SCHIZOPHRENIA_CHF": int("57" in hcc_set) * diagnostic_cats["CHF"],
            "SCHIZOPHRENIA_SEIZURES": int("57" in hcc_set) * int("79" in hcc_set),
            "DISABLED_HCC85": beneficiary.is_currently_disabled * int("85" in hcc_set),
            "DISABLED_PRESSURE_ULCER": beneficiary.is_currently_disabled * diagnostic_cats["PRESSURE_ULCER"],
            "DISABLED_HCC161": beneficiary.is_currently_disabled * int("161" in hcc_set),
            "DISABLED_HCC39": beneficiary.is_currently_disabled * int("39" in hcc_set),
            "DISABLED_HCC77": beneficiary.is_currently_disabled * int("77" in hcc_set),
            "DISABLED_HCC6": beneficiary.is_currently_disabled * int("6" in hcc_set),
        })

    elif model == "CMS-HCC Model V22":
        interactions.update({
            "HCC47_gCancer": int("47" in hcc_set) * diagnostic_cats["CANCER"],
            "HCC85_gDiabetesMellitus": int("85" in hcc_set) * diagnostic_cats["DIABETES"],
            "HCC85_gCopdCF": int("85" in hcc_set) * diagnostic_cats["gCopdCF"],
            "HCC85_gRenal": int("85" in hcc_set) * diagnostic_cats["RENAL"],
            "gRespDepandArre_gCopdCF": diagnostic_cats["CARD_RESP_FAIL"] * diagnostic_cats["gCopdCF"],
            "HCC85_HCC96": int("85" in hcc_set) * int("96" in hcc_set),
            "gSubstanceAbuse_gPsychiatric": (
                diagnostic_cats["gSubstanceUseDisorder"] * diagnostic_cats["gPsychiatric"]
            ),
            "DIABETES_CHF": diagnostic_cats["DIABETES"] * diagnostic_cats["CHF"],
            "CHF_gCopdCF": diagnostic_cats["CHF"] * diagnostic_cats["gCopdCF"],
            "gCopdCF_CARD_RESP_FAIL": diagnostic_cats["gCopdCF"] * diagnostic_cats["CARD_RESP_FAIL"],
            "SEPSIS_PRESSURE_ULCER": diagnostic_cats["SEPSIS"] * diagnostic_cats["PRESSURE_ULCER"],
            "SEPSIS_ARTIF_OPENINGS": diagnostic_cats["SEPSIS"] * int("188" in hcc_set),
            "ART_OPENINGS_PRESSURE_ULCER": int("188" in hcc_set) * diagnostic_cats["PRESSURE_ULCER"],
            "gCopdCF_ASP_SPEC_BACT_PNEUM": diagnostic_cats["gCopdCF"] * int("114" in hcc_set),
            "ASP_SPEC_BACT_PNEUM_PRES_ULC": int("114" in hcc_set) * diagnostic_cats["PRESSURE_ULCER"],
            "SEPSIS_ASP_SPEC_BACT_PNEUM": diagnostic_cats["SEPSIS"] * int("114" in hcc_set),
            "SCHIZOPHRENIA_gCopdCF": int("57" in hcc_set) * diagnostic_cats["gCopdCF"],
            "SCHIZOPHRENIA_CHF": int("57" in hcc_set) * diagnostic_cats["CHF"],
            "SCHIZOPHRENIA_SEIZURES": int("57" in hcc_set) * int("79" in hcc_set),
            "DISABLED_HCC85": beneficiary.is_currently_disabled * int("85" in hcc_set),
            "DISABLED_PRESSURE_ULCER": beneficiary.is_currently_disabled * diagnostic_cats["PRESSURE_ULCER"],
            "DISABLED_HCC161": beneficiary.is_currently_disabled * int("161" in hcc_set),
            "DISABLED_HCC39": beneficiary.is_currently_disabled * int("39" in hcc_set),
            "DISABLED_HCC77": beneficiary.is_currently_disabled * int("77" in hcc_set),
            "DISABLED_HCC6": beneficiary.is_currently_disabled * int("6" in hcc_set),
        })

    elif model == "CMS-HCC ESRD Model V24":
        interactions.update({
            "HCC47_gCancer": int("47" in hcc_set) * diagnostic_cats["CANCER"],
            "DIABETES_CHF": diagnostic_cats["DIABETES"] * diagnostic_cats["CHF"],
            "CHF_gCopdCF": diagnostic_cats["CHF"] * diagnostic_cats["gCopdCF"],
            "HCC85_gRenal_V24": int("85" in hcc_set) * diagnostic_cats["RENAL_V24"],
            "gCopdCF_CARD_RESP_FAIL": diagnostic_cats["gCopdCF"] * diagnostic_cats["CARD_RESP_FAIL"],
            "HCC85_HCC96": int("85" in hcc_set) * int("96" in hcc_set),
            "gSubUseDs_gPsych_V24": (
                diagnostic_cats["gSubstanceUseDisorder_V24"] * diagnostic_cats["gPsychiatric_V24"]
            ),
            "NONAGED_gSubUseDs_gPsych": (
                beneficiary.is_under_65
                * diagnostic_cats["gSubstanceUseDisorder_V24"]
                * diagnostic_cats["gPsychiatric_V24"]
            ),
            "NONAGED_HCC6": beneficiary.is_under_65 * int("6" in hcc_set),
            "NONAGED_HCC34": beneficiary.is_under_65 * int("34" in hcc_set),
            "NONAGED_HCC46": beneficiary.is_under_65 * int("46" in hcc_set),
            "NONAGED_HCC110": beneficiary.is_under_65 * int("110" in hcc_set),
            "NONAGED_HCC176": beneficiary.is_under_65 * int("176" in hcc_set),
            "SEPSIS_PRESSURE_ULCER_V24": diagnostic_cats["SEPSIS"] * diagnostic_cats["PRESSURE_ULCER"],
            "SEPSIS_ARTIF_OPENINGS": diagnostic_cats["SEPSIS"] * int("188" in hcc_set),
            "ART_OPENINGS_PRESS_ULCER_V24": int("188" in hcc_set) * diagnostic_cats["PRESSURE_ULCER"],
            "gCopdCF_ASP_SPEC_B_PNEUM": diagnostic_cats["gCopdCF"] * int("114" in hcc_set),
            "ASP_SPEC_B_PNEUM_PRES_ULC_V24": int("114" in hcc_set) * diagnostic_cats["PRESSURE_ULCER"],
            "SEPSIS_ASP_SPEC_BACT_PNEUM": diagnostic_cats["SEPSIS"] * int("114" in hcc_set),
            "SCHIZOPHRENIA_gCopdCF": int("57" in hcc_set) * diagnostic_cats["gCopdCF"],
            "SCHIZOPHRENIA_CHF": int("57" in hcc_set) * diagnostic_cats["CHF"],
            "SCHIZOPHRENIA_SEIZURES": int("57" in hcc_set) * int("79" in hcc_set),
            "NONAGED_HCC85": beneficiary.is_under_65 * int("85" in hcc_set),
            "NONAGED_PRESSURE_ULCER_V24": beneficiary.is_under_65 * diagnostic_cats["PRESSURE_ULCER"],
            "NONAGED_HCC161": beneficiary.is_under_65 * int("161" in hcc_set),
            "NONAGED_HCC39": beneficiary.is_under_65 * int("39" in hcc_set),
            "NONAGED_HCC77": beneficiary.is_under_65 * int("77" in hcc_set),
        })

    elif model == "CMS-HCC ESRD Model V21":
        interactions.update({
            "SEPSIS_CARD_RESP_FAIL": diagnostic_cats["SEPSIS"] * diagnostic_cats["CARD_RESP_FAIL"],
            "CANCER_IMMUNE": diagnostic_cats["CANCER"] * diagnostic_cats["IMMUNE"],
            "DIABETES_CHF": diagnostic_cats["DIABETES"] * diagnostic_cats["CHF"],
            "CHF_COPD": diagnostic_cats["CHF"] * diagnostic_cats["COPD"],
            "CHF_RENAL": diagnostic_cats["CHF"] * diagnostic_cats["RENAL"],
            "COPD_CARD_RESP_FAIL": diagnostic_cats["COPD"] * diagnostic_cats["CARD_RESP_FAIL"],
            "NONAGED_HCC6": beneficiary.is_under_65 * int("6" in hcc_set),
            "NONAGED_HCC34": beneficiary.is_under_65 * int("34" in hcc_set),
            "NONAGED_HCC46": beneficiary.is_under_65 * int("46" in hcc_set),
            "NONAGED_HCC54": beneficiary.is_under_65 * int("54" in hcc_set),
            "NONAGED_HCC55": beneficiary.is_under_65 * int("55" in hcc_set),
            "NONAGED_HCC110": beneficiary.is_under_65 * int("110" in hcc_set),
            "NONAGED_HCC176": beneficiary.is_under_65 * int("176" in hcc_set),
            "SEPSIS_PRESSURE_ULCER": diagnostic_cats["SEPSIS"] * diagnostic_cats["PRESSURE_ULCER"],
            "SEPSIS_ARTIF_OPENINGS": diagnostic_cats["SEPSIS"] * int("188" in hcc_set),
            "ART_OPENINGS_PRESSURE_ULCER": int("188" in hcc_set) * diagnostic_cats["PRESSURE_ULCER"],
            "COPD_ASP_SPEC_BACT_PNEUM": diagnostic_cats["COPD"] * int("114" in hcc_set),
            "ASP_SPEC_BACT_PNEUM_PRES_ULC": int("114" in hcc_set) * diagnostic_cats["PRESSURE_ULCER"],
            "SEPSIS_ASP_SPEC_BACT_PNEUM": diagnostic_cats["SEPSIS"] * int("114" in hcc_set),
            "SCHIZOPHRENIA_COPD": int("57" in hcc_set) * diagnostic_cats["COPD"],
            "SCHIZOPHRENIA_CHF": int("57" in hcc_set) * diagnostic_cats["CHF"],
            "SCHIZOPHRENIA_SEIZURES": int("57" in hcc_set) * int("79" in hcc_set),
            "NONAGED_HCC85": beneficiary.is_under_65 * int("85" in hcc_set),
            "NONAGED_PRESSURE_ULCER": beneficiary.is_under_65 * diagnostic_cats["PRESSURE_ULCER"],
            "NONAGED_HCC161": beneficiary.is_under_65 * int("161" in hcc_set),
            "NONAGED_HCC39": beneficiary.is_under_65 * int("39" in hcc_set),
            "NONAGED_HCC77": beneficiary.is_under_65 * int("77" in hcc_set),
        })

    elif model == "RxHCC Model V08":
        interactions.update({
            "NonAged_RXHCC1": beneficiary.is_under_65 * int("1" in hcc_set),
            "NonAged_RXHCC130": beneficiary.is_under_65 * int("130" in hcc_set),
            "NonAged_RXHCC131": beneficiary.is_under_65 * int("131" in hcc_set),
            "NonAged_RXHCC132": beneficiary.is_under_65 * int("132" in hcc_set),
            "NonAged_RXHCC133": beneficiary.is_under_65 * int("133" in hcc_set),
            "NonAged_RXHCC159": beneficiary.is_under_65 * int("159" in hcc_set),
            "NonAged_RXHCC163": beneficiary.is_under_65 * int("163" in hcc_set),
        })

    # Return only non-zero interactions
    return {k: v for k, v in interactions.items() if v > 0}


def compute_interactions(
    beneficiary: Beneficiary,
    hcc_set: Set[str],
    model: ModelType = "CMS-HCC Model V28",
) -> Dict:
    """
    Calculate all HCC interaction variables.

    Combines demographic, dual status, disease, and HCC count interactions
    for the complete interaction calculation.

    Args:
        beneficiary: Beneficiary demographics
        hcc_set: Set of active HCC codes
        model: HCC model being used

    Returns:
        Dict of interaction variable names to values (1 or 0)
    """
    # Start with demographic interactions
    interactions = create_demographic_interactions(beneficiary)

    # Add dual status interactions
    interactions.update(create_dual_interactions(beneficiary))

    # Get diagnostic categories
    diagnostic_cats = get_diagnostic_categories(model, hcc_set)

    # Add disease interactions
    interactions.update(
        create_disease_interactions(model, diagnostic_cats, beneficiary, hcc_set)
    )

    # Add HCC counts
    interactions.update(create_hcc_count_interactions(hcc_set))

    return interactions


# Backwards compatibility alias
apply_interactions = compute_interactions
