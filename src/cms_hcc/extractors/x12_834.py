"""
X12 834 Enrollment Extractor
============================

Extracts enrollment and demographic data from X12 834 Benefit Enrollment
transactions. Supports California DHCS Medi-Cal formats with FAME fields.

Key Features:
- Dual eligibility detection
- Medicare status code mapping
- California aid code to dual status mapping
- Coverage period tracking
- Medicaid loss detection
"""

from typing import List, Optional, Dict, Tuple
from pydantic import BaseModel
from datetime import datetime, date

from cms_hcc.schemas import Beneficiary, EnrollmentRecord, CoveragePeriod
from cms_hcc.constants import (
    VALID_DUAL_CODES,
    FULL_BENEFIT_DUAL_CODES,
    PARTIAL_BENEFIT_DUAL_CODES,
    VALID_CREC_VALUES,
    X12_SEX_CODE_MAPPING,
    NON_DUAL_CODE,
    map_medicare_status_to_dual_code,
    map_aid_code_to_dual_status,
)
from cms_hcc.loaders import load_race_ethnicity


# =============================================================================
# Module-Level Cache
# =============================================================================

_RACE_ETHNICITY_CACHE: Optional[Dict[str, str]] = None


def _get_race_ethnicity_mapping() -> Dict[str, str]:
    """Lazy load race/ethnicity mapping."""
    global _RACE_ETHNICITY_CACHE
    if _RACE_ETHNICITY_CACHE is None:
        try:
            _RACE_ETHNICITY_CACHE = load_race_ethnicity()
        except (FileNotFoundError, RuntimeError):
            _RACE_ETHNICITY_CACHE = {}
    return _RACE_ETHNICITY_CACHE


# =============================================================================
# Constants
# =============================================================================

TRANSACTION_TYPES = {"005010X220A1": "834"}

LANGUAGE_CODES = {
    "SPA": "Spanish",
    "ENG": "English",
    "CHI": "Chinese",
    "VIE": "Vietnamese",
    "KOR": "Korean",
    "TAG": "Tagalog",
    "ARM": "Armenian",
    "FAR": "Farsi",
    "ARA": "Arabic",
    "RUS": "Russian",
    "JPN": "Japanese",
    "HIN": "Hindi",
    "CAM": "Cambodian",
    "HMO": "Hmong",
    "LAO": "Lao",
    "THA": "Thai",
}

# Coverage detection keywords
MEDICARE_KEYWORDS = {
    "MEDICARE", "MA", "PART A", "PART B", "PART C", "PART D",
    "MEDICARE ADVANTAGE", "MA-PD",
}
MEDICAID_KEYWORDS = {"MEDICAID", "MEDI-CAL", "MEDI CAL", "MEDIC-AID", "LTC"}
SNP_KEYWORDS = {"SNP", "SPECIAL NEEDS", "D-SNP", "DSNP", "DUAL ELIGIBLE SNP"}
LTI_KEYWORDS = {
    "LTC", "LONG TERM CARE", "LONG-TERM CARE", "NURSING HOME",
    "SKILLED NURSING", "SNF", "INSTITUTIONALIZED",
}


# =============================================================================
# Context Models
# =============================================================================

class PlanPeriodContext(BaseModel):
    """Tracks a single health plan coverage period."""
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    plan_code: Optional[str] = None
    plan_status: Optional[str] = None
    aid_codes: Optional[str] = None


class MemberContext(BaseModel):
    """Tracks member-level data within an 834 transaction."""
    # Identifiers
    member_id: Optional[str] = None
    mbi: Optional[str] = None
    medicaid_id: Optional[str] = None
    hic: Optional[str] = None

    # Name
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    middle_name: Optional[str] = None

    # Demographics
    dob: Optional[str] = None
    sex: Optional[str] = None
    race: Optional[str] = None
    language: Optional[str] = None
    death_date: Optional[str] = None

    # Address
    address_1: Optional[str] = None
    address_2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip: Optional[str] = None
    phone: Optional[str] = None

    # Coverage Status
    maintenance_type: Optional[str] = None
    maintenance_reason_code: Optional[str] = None
    benefit_status_code: Optional[str] = None
    coverage_start_date: Optional[str] = None
    coverage_end_date: Optional[str] = None

    # Medicare/Medicaid Status
    has_medicare: bool = False
    has_medicaid: bool = False
    medicare_status_code: Optional[str] = None
    medi_cal_aid_code: Optional[str] = None
    dual_elgbl_cd: Optional[str] = None

    # CA DHCS / FAME Specific
    fame_county_id: Optional[str] = None
    case_number: Optional[str] = None
    fame_card_issue_date: Optional[str] = None
    fame_redetermination_date: Optional[str] = None
    fame_death_date: Optional[str] = None
    primary_aid_code: Optional[str] = None
    carrier_code: Optional[str] = None
    fed_contract_number: Optional[str] = None
    client_reporting_cat: Optional[str] = None
    res_addr_flag: Optional[str] = None
    reas_add_ind: Optional[str] = None
    res_zip_deliv_code: Optional[str] = None
    cin_check_digit: Optional[str] = None

    # Risk Adjustment Fields
    orec: Optional[str] = None
    crec: Optional[str] = None
    snp: bool = False
    low_income: bool = False
    lti: bool = False

    # Health Plan Info
    hcp_code: Optional[str] = None
    hcp_status: Optional[str] = None
    amount_qualifier: Optional[str] = None
    amount: Optional[float] = None

    # Coverage History
    plan_history: List[PlanPeriodContext] = []
    current_plan: Optional[PlanPeriodContext] = None


# =============================================================================
# Utility Functions
# =============================================================================

def get_element(segment: List[str], index: int, default: Optional[str] = None) -> Optional[str]:
    """Safely get value from segment at given index."""
    if len(segment) > index and segment[index]:
        return segment[index]
    return default


def parse_date_yyyymmdd(date_str: str) -> Optional[str]:
    """Convert 8-digit date (YYYYMMDD) to ISO format (YYYY-MM-DD)."""
    if not date_str or len(date_str) < 8:
        return None
    try:
        year, month, day = int(date_str[:4]), int(date_str[4:6]), int(date_str[6:8])
        if 1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31:
            return f"{year:04d}-{month:02d}-{day:02d}"
    except (ValueError, IndexError):
        pass
    return None


def parse_date_yymmdd(date_str: str) -> Optional[str]:
    """Convert 6-digit date (YYMMDD) to ISO format (YYYY-MM-DD)."""
    if not date_str or len(date_str) < 6:
        return None
    try:
        yy = int(date_str[:2])
        year = 2000 + yy if yy < 50 else 1900 + yy
        return f"{year}-{date_str[2:4]}-{date_str[4:6]}"
    except (ValueError, IndexError):
        return None


def strip_leading_zeros(value: str) -> str:
    """Strip leading zeros but keep at least one character."""
    return value.lstrip("0") or value


def get_composite_part(value: str, index: int) -> Optional[str]:
    """Get part from semicolon-delimited composite value (0-indexed)."""
    if not value:
        return None
    parts = value.split(";")
    if len(parts) > index and parts[index]:
        return parts[index]
    return None


def calculate_age(dob: str, reference_date: Optional[str] = None) -> Optional[int]:
    """Calculate age from DOB in YYYY-MM-DD format."""
    if not dob:
        return None
    try:
        birth_date = datetime.strptime(dob, "%Y-%m-%d").date()
        ref_date = (
            datetime.strptime(reference_date, "%Y-%m-%d").date()
            if reference_date
            else date.today()
        )
        age = ref_date.year - birth_date.year
        if (ref_date.month, ref_date.day) < (birth_date.month, birth_date.day):
            age -= 1
        return age
    except (ValueError, AttributeError):
        return None


def is_new_enrollee(coverage_start: Optional[str], reference: Optional[str] = None) -> bool:
    """Determine if member is new enrollee (<= 3 months since start)."""
    if not coverage_start:
        return False
    try:
        start_date = datetime.strptime(coverage_start, "%Y-%m-%d").date()
        ref_date = (
            datetime.strptime(reference, "%Y-%m-%d").date()
            if reference
            else date.today()
        )
        months_diff = (ref_date.year - start_date.year) * 12 + (ref_date.month - start_date.month)
        return months_diff <= 3
    except (ValueError, AttributeError):
        return False


def contains_any_keyword(text: str, keywords: set) -> bool:
    """Check if text contains any of the keywords (case-insensitive)."""
    text_upper = text.upper()
    return any(kw in text_upper for kw in keywords)


def parse_race_code(raw_value: Optional[str]) -> Optional[str]:
    """Parse race code from DMG05 and translate to human-readable name."""
    if not raw_value:
        return None

    code = raw_value
    if ":" in raw_value:
        parts = raw_value.split(":")
        code = next((p for p in reversed(parts) if p), raw_value)

    mapping = _get_race_ethnicity_mapping()
    return mapping.get(code, raw_value)


# =============================================================================
# Dual Eligibility Logic
# =============================================================================

def determine_dual_status(member: MemberContext) -> str:
    """
    Derive dual eligibility code from available data.
    
    Priority: explicit code > aid code mapping > medicare status > both coverages
    """
    if member.dual_elgbl_cd in VALID_DUAL_CODES:
        return member.dual_elgbl_cd

    if member.medi_cal_aid_code:
        dual_code = map_aid_code_to_dual_status(member.medi_cal_aid_code)
        if dual_code != NON_DUAL_CODE:
            return dual_code

    if member.medicare_status_code:
        dual_code = map_medicare_status_to_dual_code(member.medicare_status_code)
        if dual_code != NON_DUAL_CODE:
            return dual_code

    if member.has_medicare and (member.has_medicaid or member.medicaid_id):
        return "08"  # Other Full Dual

    return NON_DUAL_CODE


def classify_dual_benefit_level(dual_code: str) -> Tuple[bool, bool]:
    """Return (is_full_benefit_dual, is_partial_benefit_dual)."""
    return dual_code in FULL_BENEFIT_DUAL_CODES, dual_code in PARTIAL_BENEFIT_DUAL_CODES


# =============================================================================
# REF Segment Parsers
# =============================================================================

def parse_ref_23(value: str, member: MemberContext) -> None:
    """REF*23: CIN check digit and card issue date."""
    member.cin_check_digit = get_composite_part(value, 0)
    card_date = get_composite_part(value, 1)
    if card_date and len(card_date) >= 8:
        member.fame_card_issue_date = parse_date_yyyymmdd(card_date[:8])


def parse_ref_3h(value: str, member: MemberContext) -> None:
    """REF*3H: County, AID code, case number."""
    member.fame_county_id = get_composite_part(value, 0)
    aid_code = get_composite_part(value, 1)
    if aid_code and not member.medi_cal_aid_code:
        member.medi_cal_aid_code = aid_code
    member.case_number = get_composite_part(value, 2)


def parse_ref_6o(value: str, member: MemberContext) -> None:
    """REF*6O: Address flags and delivery code."""
    member.res_addr_flag = get_composite_part(value, 1)
    member.reas_add_ind = get_composite_part(value, 2)
    zip_code = get_composite_part(value, 4)
    if zip_code:
        member.res_zip_deliv_code = strip_leading_zeros(zip_code)


def parse_ref_dx(value: str, member: MemberContext) -> None:
    """REF*DX: Federal contract, carrier, policy start."""
    member.fed_contract_number = get_composite_part(value, 0)
    carrier = get_composite_part(value, 1)
    if carrier:
        member.carrier_code = strip_leading_zeros(carrier)
    policy_start = get_composite_part(value, 2)
    if policy_start and len(policy_start) >= 8:
        member.coverage_start_date = parse_date_yyyymmdd(policy_start[:8])


def parse_ref_17(value: str, member: MemberContext) -> None:
    """REF*17: FAME redetermination date (YYYYMM)."""
    yyyymm = get_composite_part(value, 0)
    if yyyymm and len(yyyymm) >= 6:
        member.fame_redetermination_date = f"{yyyymm[:4]}-{yyyymm[4:6]}-01"


def process_ref_segment(
    qualifier: str, value: str, member: MemberContext, in_hd_loop: bool
) -> None:
    """Process REF segment based on qualifier."""
    # HD-loop specific
    if in_hd_loop and member.current_plan and qualifier == "CE":
        member.current_plan.aid_codes = value
        if not member.primary_aid_code:
            member.primary_aid_code = get_composite_part(value, 0)
        return

    # Member identifiers
    if qualifier == "0F" and not member.member_id:
        member.member_id = value
    elif qualifier == "ZZ" and not member.member_id:
        member.member_id = value
    elif qualifier == "6P":
        member.mbi = value
        member.has_medicare = True
    elif qualifier == "F6":
        member.hic = value
        if not member.mbi:
            member.mbi = value
        member.has_medicare = True
    elif qualifier == "1D":
        parts = [p for p in value.split(";") if p]
        member.medicaid_id = parts[-1] if parts else value
        member.has_medicaid = True
    elif qualifier == "23":
        parse_ref_23(value, member)
        member.has_medicaid = True
    elif qualifier == "ABB":
        member.medicare_status_code = value
    elif qualifier == "AB":
        member.medi_cal_aid_code = value
    elif qualifier == "3H":
        parse_ref_3h(value, member)
    elif qualifier == "6O":
        parse_ref_6o(value, member)
    elif qualifier == "RB":
        member.primary_aid_code = value
    elif qualifier == "CE" and not member.primary_aid_code:
        member.primary_aid_code = get_composite_part(value, 0)
    elif qualifier == "ZX" and not member.fame_county_id:
        member.fame_county_id = value
    elif qualifier == "17":
        if in_hd_loop:
            member.client_reporting_cat = value
        else:
            parse_ref_17(value, member)
    elif qualifier == "DX":
        parse_ref_dx(value, member)
    elif qualifier == "F5" and value in VALID_DUAL_CODES:
        member.dual_elgbl_cd = value
    elif qualifier == "DY" and value in VALID_CREC_VALUES:
        member.crec = value
    elif qualifier == "EJ":
        member.low_income = value.upper() in ("Y", "YES", "1", "TRUE")


def process_hd_segment(segment: List[str], member: MemberContext) -> None:
    """Process HD (Health Coverage) segment."""
    # Save previous plan context
    if member.current_plan:
        member.plan_history.append(member.current_plan)

    member.current_plan = PlanPeriodContext()

    # Parse plan code and status from HD04
    plan_desc = get_element(segment, 4, "")
    if plan_desc and ";" in plan_desc:
        parts = plan_desc.split(";")
        if parts[0]:
            plan_code = strip_leading_zeros(parts[0])
            member.current_plan.plan_code = plan_code
            if not member.hcp_code:
                member.hcp_code = plan_code
        if len(parts) > 1 and parts[1]:
            plan_status = strip_leading_zeros(parts[1])
            member.current_plan.plan_status = plan_status
            if not member.hcp_status:
                member.hcp_status = plan_status

    # Detect coverage types
    insurance_line = get_element(segment, 3, "")
    insurance_type = get_element(segment, 6, "")
    combined = f"{insurance_line} {plan_desc} {insurance_type}"

    if contains_any_keyword(combined, MEDICARE_KEYWORDS):
        member.has_medicare = True
    if contains_any_keyword(combined, MEDICAID_KEYWORDS):
        member.has_medicaid = True
    if contains_any_keyword(combined, SNP_KEYWORDS):
        member.snp = True
        if any(kw in combined.upper() for kw in ("D-SNP", "DSNP", "DUAL")):
            member.has_medicare = True
            member.has_medicaid = True
    if contains_any_keyword(combined, LTI_KEYWORDS):
        member.lti = True


def finalize_member(
    member: MemberContext, source: str, report_date: str
) -> EnrollmentRecord:
    """Convert MemberContext to EnrollmentRecord."""
    if member.current_plan:
        member.plan_history.append(member.current_plan)
        member.current_plan = None

    age = calculate_age(member.dob)
    dual_code = determine_dual_status(member)
    is_fbd, is_pbd = classify_dual_benefit_level(dual_code)
    new_enrollee_flag = is_new_enrollee(member.coverage_start_date)

    plan_history = [
        CoveragePeriod(
            start_date=period.start_date,
            end_date=period.end_date,
            plan_code=period.plan_code,
            plan_status=period.plan_status,
            aid_codes=period.aid_codes,
        )
        for period in member.plan_history
    ]

    return EnrollmentRecord(
        source=source,
        report_date=report_date,
        member_id=member.member_id,
        mbi=member.mbi,
        medicaid_id=member.medicaid_id,
        hic=member.hic,
        cin_check_digit=member.cin_check_digit,
        first_name=member.first_name,
        last_name=member.last_name,
        middle_name=member.middle_name,
        dob=member.dob,
        age=age,
        sex=member.sex,
        race=member.race,
        language=member.language,
        death_date=member.death_date,
        address_1=member.address_1,
        address_2=member.address_2,
        city=member.city,
        state=member.state,
        zip=member.zip,
        phone=member.phone,
        maintenance_type=member.maintenance_type,
        maintenance_reason_code=member.maintenance_reason_code,
        benefit_status_code=member.benefit_status_code,
        coverage_start_date=member.coverage_start_date,
        coverage_end_date=member.coverage_end_date,
        has_medicare=member.has_medicare,
        has_medicaid=member.has_medicaid,
        dual_elgbl_cd=dual_code,
        is_full_benefit_dual=is_fbd,
        is_partial_benefit_dual=is_pbd,
        medicare_status_code=member.medicare_status_code,
        medi_cal_aid_code=member.medi_cal_aid_code,
        fame_county_id=member.fame_county_id,
        case_number=member.case_number,
        fame_card_issue_date=member.fame_card_issue_date,
        fame_redetermination_date=member.fame_redetermination_date,
        fame_death_date=member.fame_death_date,
        primary_aid_code=member.primary_aid_code,
        carrier_code=member.carrier_code,
        fed_contract_number=member.fed_contract_number,
        client_reporting_cat=member.client_reporting_cat,
        res_addr_flag=member.res_addr_flag,
        reas_add_ind=member.reas_add_ind,
        res_zip_deliv_code=member.res_zip_deliv_code,
        orec=member.orec,
        crec=member.crec,
        snp=member.snp,
        low_income=member.low_income,
        lti=member.lti,
        new_enrollee=new_enrollee_flag,
        hcp_code=member.hcp_code,
        hcp_status=member.hcp_status,
        amount_qualifier=member.amount_qualifier,
        amount=member.amount,
        hcp_history=plan_history,
    )


def parse_enrollment_transaction(
    segments: List[List[str]], source: str = None, report_date: str = None
) -> List[EnrollmentRecord]:
    """Parse enrollment data from 834 transaction segments."""
    enrollments = []
    member = MemberContext()
    in_hd_loop = False

    for segment in segments:
        if len(segment) < 2:
            continue

        seg_id = segment[0]

        # BGN - Source identifier
        if seg_id == "BGN" and len(segment) >= 3:
            bgn_ref = get_element(segment, 2)
            if bgn_ref and "-" in bgn_ref:
                parts = bgn_ref.split("-")
                if len(parts) >= 2:
                    source = f"{parts[0]}-{parts[1]}"
                    if "south la" in bgn_ref.lower():
                        source = f"SLA-{source}"

        # N1*IN - Plan name
        elif seg_id == "N1" and get_element(segment, 1) == "IN":
            plan_name = get_element(segment, 2, "")
            if "South LA" in plan_name and source and not source.startswith("SLA-"):
                source = f"SLA-{source}"

        # INS - Start of member loop
        elif seg_id == "INS" and len(segment) >= 3:
            if member.member_id or member.has_medicare or member.has_medicaid:
                enrollments.append(finalize_member(member, source, report_date))
            member = MemberContext()
            in_hd_loop = False
            member.maintenance_type = get_element(segment, 3)
            member.maintenance_reason_code = get_element(segment, 4)
            member.benefit_status_code = get_element(segment, 5)

        # REF - Reference identifiers
        elif seg_id == "REF" and len(segment) >= 3:
            value = get_element(segment, 2)
            if value:
                process_ref_segment(segment[1], value, member, in_hd_loop)

        # NM1*IL - Member name
        elif seg_id == "NM1" and get_element(segment, 1) == "IL":
            member.last_name = get_element(segment, 3)
            member.first_name = get_element(segment, 4)
            member.middle_name = get_element(segment, 5)
            if len(segment) > 9:
                id_val = get_element(segment, 9)
                if id_val and not member.member_id:
                    member.member_id = id_val

        # PER - Contact (phone)
        elif seg_id == "PER":
            for i, val in enumerate(segment):
                if val == "TE" and i + 1 < len(segment):
                    member.phone = segment[i + 1]
                    break

        # N3 - Address
        elif seg_id == "N3":
            member.address_1 = get_element(segment, 1)
            member.address_2 = get_element(segment, 2)

        # N4 - City/State/Zip
        elif seg_id == "N4" and len(segment) >= 4:
            city = get_element(segment, 1)
            state = get_element(segment, 2)
            if city and state and city.upper().endswith(" " + state.upper()):
                city = city[:-len(state)-1].strip()
            member.city = city
            member.state = state
            member.zip = get_element(segment, 3)
            if len(segment) > 6 and segment[5] == "CY" and not member.fame_county_id:
                member.fame_county_id = get_element(segment, 6)

        # LUI - Language
        elif seg_id == "LUI" and len(segment) >= 3:
            lang_code = get_element(segment, 2)
            if lang_code:
                member.language = LANGUAGE_CODES.get(lang_code.upper(), lang_code)

        # DMG - Demographics
        elif seg_id == "DMG" and len(segment) >= 3:
            dob_str = get_element(segment, 2)
            if dob_str:
                member.dob = parse_date_yyyymmdd(dob_str)
            sex = get_element(segment, 3)
            if sex in X12_SEX_CODE_MAPPING:
                member.sex = X12_SEX_CODE_MAPPING[sex]
            member.race = parse_race_code(get_element(segment, 5))
            death_str = get_element(segment, 6)
            if death_str and len(death_str) >= 8:
                member.death_date = parse_date_yyyymmdd(death_str[:8])

        # DTP - Dates
        elif seg_id == "DTP" and len(segment) >= 4:
            qualifier = segment[1]
            fmt = segment[2]
            date_val = get_element(segment, 3)
            if date_val and fmt.endswith("D8"):
                parsed = parse_date_yyyymmdd(date_val[:8] if len(date_val) >= 8 else date_val)
                if parsed:
                    if in_hd_loop and member.current_plan:
                        if qualifier == "348":
                            member.current_plan.start_date = parsed
                            if not member.coverage_start_date:
                                member.coverage_start_date = parsed
                        elif qualifier == "349":
                            member.current_plan.end_date = parsed
                            if not member.coverage_end_date:
                                member.coverage_end_date = parsed
                    else:
                        if qualifier == "348" and not member.coverage_start_date:
                            member.coverage_start_date = parsed
                        elif qualifier == "349" and not member.coverage_end_date:
                            member.coverage_end_date = parsed
                        elif qualifier == "338":
                            if not member.coverage_start_date:
                                member.coverage_start_date = parsed
                            member.has_medicare = True
                        elif qualifier == "435":
                            member.death_date = parsed
                            member.fame_death_date = parsed

        # HD - Health coverage
        elif seg_id == "HD" and len(segment) >= 4:
            process_hd_segment(segment, member)
            in_hd_loop = True

        # AMT - Amount
        elif seg_id == "AMT" and len(segment) >= 3:
            member.amount_qualifier = get_element(segment, 1)
            amt_val = get_element(segment, 2)
            if amt_val:
                try:
                    member.amount = float(amt_val)
                except ValueError:
                    pass

    # Finalize last member
    if member.member_id or member.has_medicare or member.has_medicaid:
        enrollments.append(finalize_member(member, source, report_date))

    return enrollments


# =============================================================================
# Public API Functions
# =============================================================================

def parse_x12_834(content: str) -> List[EnrollmentRecord]:
    """
    Parse X12 834 enrollment file and extract enrollment data.

    Supports the 834 5010 format with extensions for California DHCS
    Medi-Cal FAME fields.

    Args:
        content: Raw X12 834 file content

    Returns:
        List of EnrollmentRecord objects

    Raises:
        ValueError: If content is empty or format is invalid

    Example:
        >>> with open("enrollment.txt") as f:
        ...     content = f.read()
        >>> enrollments = parse_x12_834(content)
        >>> for enr in enrollments:
        ...     print(f"Member: {enr.member_id}, Dual: {enr.dual_elgbl_cd}")
    """
    if not content:
        raise ValueError("Input X12 834 data cannot be empty")

    segments = [
        seg.strip().split("*")
        for seg in content.split("~")
        if seg.strip()
    ]

    if not segments:
        raise ValueError("No valid segments found in 834 data")

    # Validate 834 structure
    segment_ids = {seg[0] for seg in segments if seg}
    has_isa = "ISA" in segment_ids
    has_st_834 = any(
        seg[0] == "ST" and len(seg) > 1 and seg[1] == "834"
        for seg in segments
    )
    if not has_isa and not has_st_834:
        raise ValueError("Invalid or unsupported 834 format")

    # Extract header info
    source = None
    report_date = None

    for segment in segments:
        seg_id = segment[0]

        if seg_id == "ISA" and len(segment) > 9:
            source = get_element(segment, 6)
            if source:
                source = source.strip()
            isa_date = get_element(segment, 9)
            if isa_date:
                report_date = parse_date_yymmdd(isa_date)

        elif seg_id == "GS" and len(segment) > 4:
            if not source:
                source = get_element(segment, 2)
            gs_date = get_element(segment, 4)
            if gs_date and len(gs_date) >= 8:
                report_date = parse_date_yyyymmdd(gs_date[:8])
            if len(segment) > 8 and segment[8] not in TRANSACTION_TYPES:
                raise ValueError("Invalid or unsupported 834 format")
            break

    return parse_enrollment_transaction(segments, source, report_date)


def convert_enrollment_to_beneficiary(enrollment: EnrollmentRecord) -> Beneficiary:
    """
    Convert EnrollmentRecord to Beneficiary for risk calculation.

    Args:
        enrollment: EnrollmentRecord from 834 parsing

    Returns:
        Beneficiary object for use with RiskCalculator
    """
    return Beneficiary(
        age=enrollment.age or 0,
        sex=enrollment.sex or "M",
        dual_status=enrollment.dual_elgbl_cd,
        original_entitlement=enrollment.orec or "",
        current_entitlement=enrollment.crec or "",
        is_new_enrollee=enrollment.new_enrollee,
        is_snp_member=enrollment.snp,
        is_low_income=enrollment.low_income,
        is_institutionalized=enrollment.lti,
    )


def check_medicaid_loss(enrollment: EnrollmentRecord, within_days: int = 90) -> bool:
    """
    Check if member will lose Medicaid coverage within specified days.

    Args:
        enrollment: EnrollmentRecord to check
        within_days: Number of days to look ahead (default 90)

    Returns:
        True if Medicaid coverage ends within the specified period
    """
    if not enrollment.coverage_end_date or not enrollment.has_medicaid:
        return False
    try:
        end_date = datetime.strptime(enrollment.coverage_end_date, "%Y-%m-%d").date()
        days_until_end = (end_date - date.today()).days
        return 0 <= days_until_end <= within_days
    except (ValueError, AttributeError):
        return False


def is_medicaid_terminated(enrollment: EnrollmentRecord) -> bool:
    """Check if Medicaid coverage is being terminated (maintenance type 024)."""
    return enrollment.maintenance_type == "024"


def get_medicaid_status(enrollment: EnrollmentRecord) -> Dict:
    """
    Get comprehensive Medicaid coverage status for monitoring.

    Returns dict with:
    - member_id
    - has_medicaid
    - has_medicare
    - dual_status
    - is_full_benefit_dual
    - is_partial_benefit_dual
    - coverage_end_date
    - is_termination
    - losing_medicaid_30d/60d/90d
    """
    return {
        "member_id": enrollment.member_id,
        "has_medicaid": enrollment.has_medicaid,
        "has_medicare": enrollment.has_medicare,
        "dual_status": enrollment.dual_elgbl_cd,
        "is_full_benefit_dual": enrollment.is_full_benefit_dual,
        "is_partial_benefit_dual": enrollment.is_partial_benefit_dual,
        "coverage_end_date": enrollment.coverage_end_date,
        "is_termination": is_medicaid_terminated(enrollment),
        "losing_medicaid_30d": check_medicaid_loss(enrollment, 30),
        "losing_medicaid_60d": check_medicaid_loss(enrollment, 60),
        "losing_medicaid_90d": check_medicaid_loss(enrollment, 90),
    }


# =============================================================================
# Backwards Compatibility Aliases
# =============================================================================

extract_enrollment_834 = parse_x12_834
enrollment_to_demographics = convert_enrollment_to_beneficiary
is_losing_medicaid = check_medicaid_loss
medicaid_status_summary = get_medicaid_status
