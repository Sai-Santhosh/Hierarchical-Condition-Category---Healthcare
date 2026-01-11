"""
CMS-HCC Data Schemas
====================

Pydantic models for type-safe data handling throughout the risk adjustment process.
All models are immutable by default and support JSON serialization.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Literal, Dict, Set, Any, Union
from datetime import date


# =============================================================================
# Type Definitions
# =============================================================================

ModelType = Literal[
    "CMS-HCC Model V22",
    "CMS-HCC Model V24",
    "CMS-HCC Model V28",
    "CMS-HCC ESRD Model V21",
    "CMS-HCC ESRD Model V24",
    "RxHCC Model V08",
]
"""Supported HCC model identifiers."""

CoefficientPrefix = Literal[
    # CMS-HCC Community prefixes
    "CNA_",   # Community, Non-Dual, Aged
    "CND_",   # Community, Non-Dual, Disabled
    "CFA_",   # Community, Full Benefit Dual, Aged
    "CFD_",   # Community, Full Benefit Dual, Disabled
    "CPA_",   # Community, Partial Benefit Dual, Aged
    "CPD_",   # Community, Partial Benefit Dual, Disabled
    # CMS-HCC Institutional
    "INS_",   # Long-Term Institutionalized
    # CMS-HCC New Enrollee
    "NE_",    # New Enrollee
    "SNPNE_", # Special Needs Plan New Enrollee
    # ESRD Dialysis
    "DI_",    # Dialysis
    "DNE_",   # Dialysis New Enrollee
    # ESRD Graft
    "GI_",    # Graft, Institutionalized
    "GNE_",   # Graft, New Enrollee
    "GFPA_",  # Graft, Full Benefit Dual, Aged
    "GFPN_",  # Graft, Full Benefit Dual, Non-Aged
    "GNPA_",  # Graft, Non-Dual, Aged
    "GNPN_",  # Graft, Non-Dual, Non-Aged
    # ESRD Transplant
    "TRANSPLANT_KIDNEY_ONLY_1M",
    "TRANSPLANT_KIDNEY_ONLY_2M",
    "TRANSPLANT_KIDNEY_ONLY_3M",
    # RxHCC Community Enrollee
    "Rx_CE_LowAged_",
    "Rx_CE_LowNoAged_",
    "Rx_CE_NoLowAged_",
    "Rx_CE_NoLowNoAged_",
    "Rx_CE_LTI_",
    # RxHCC New Enrollee
    "Rx_NE_Lo_",
    "Rx_NE_NoLo_",
    "Rx_NE_LTI_",
]
"""Valid coefficient prefix overrides for manual demographic categorization."""

# File type hints for bundled data files
ProcedureFilterFile = Union[
    Literal[
        "ra_eligible_cpt_hcpcs_2023.csv",
        "ra_eligible_cpt_hcpcs_2024.csv",
        "ra_eligible_cpt_hcpcs_2025.csv",
        "ra_eligible_cpt_hcpcs_2026.csv",
    ],
    str,
]

DiagnosisMappingFile = Union[
    Literal["ra_dx_to_cc_2025.csv", "ra_dx_to_cc_2026.csv"],
    str,
]

HierarchyFile = Union[
    Literal["ra_hierarchies_2025.csv", "ra_hierarchies_2026.csv"],
    str,
]

ChronicConditionFile = Union[
    Literal["hcc_is_chronic.csv", "hcc_is_chronic_without_esrd_model.csv"],
    str,
]

CoefficientFile = Union[
    Literal["ra_coefficients_2025.csv", "ra_coefficients_2026.csv"],
    str,
]


# =============================================================================
# Beneficiary Demographics
# =============================================================================

class Beneficiary(BaseModel):
    """
    Medicare beneficiary demographic information for risk adjustment.

    This model captures all demographic factors that influence HCC risk scores,
    including age, sex, dual eligibility, and entitlement status.

    Attributes:
        age: Beneficiary age in years (required)
        sex: Biological sex - 'M' or 'F' (required)
        dual_status: Dual eligibility code ('00'-'10', NA for unknown)
        original_entitlement: Original reason for Medicare entitlement (OREC)
        current_entitlement: Current reason for Medicare entitlement (CREC)
        is_new_enrollee: True if enrolled in Medicare < 12 months
        is_snp_member: True if enrolled in a Special Needs Plan
        is_low_income: True if receiving low-income subsidy (Part D)
        is_institutionalized: True if long-term institutionalized
        months_since_transplant: Months since kidney transplant (ESRD models)
    """

    age: Union[int, float] = Field(
        ...,
        description="Beneficiary age in years",
        ge=0,
    )
    sex: Literal["M", "F", "1", "2"] = Field(
        ...,
        description="Biological sex (M/F or 1/2)",
    )
    dual_status: Optional[
        Literal[None, "", "NA", "99", "00", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]
    ] = Field(
        "NA",
        description="Dual eligibility status code",
    )
    original_entitlement: Optional[Literal[None, "", "0", "1", "2", "3"]] = Field(
        "",
        description="Original reason for entitlement (OREC): 0=Age, 1=Disability, 2=ESRD, 3=Both",
    )
    current_entitlement: Optional[Literal[None, "", "0", "1", "2", "3"]] = Field(
        "",
        description="Current reason for entitlement (CREC): 0=Age, 1=Disability, 2=ESRD, 3=Both",
    )
    is_new_enrollee: Optional[bool] = Field(
        False,
        description="True if beneficiary has < 12 months Medicare enrollment",
    )
    is_snp_member: Optional[bool] = Field(
        False,
        description="True if enrolled in a Special Needs Plan",
    )
    is_low_income: Optional[bool] = Field(
        False,
        description="True if receiving Part D low-income subsidy",
    )
    is_institutionalized: Optional[bool] = Field(
        False,
        description="True if long-term institutionalized (LTI)",
    )
    months_since_transplant: Optional[int] = Field(
        None,
        description="Months since kidney transplant (ESRD models only)",
    )

    # Derived fields (computed during risk calculation)
    version: Optional[str] = Field(
        "V2",
        description="Categorization version used (V2, V4, V6)",
    )
    demographic_category: Optional[str] = Field(
        None,
        description="Computed age-sex category code",
    )
    is_under_65: Optional[bool] = Field(
        False,
        description="True if age <= 64",
    )
    was_originally_disabled: Optional[bool] = Field(
        False,
        description="True if originally disabled but now aged",
    )
    is_currently_disabled: Optional[bool] = Field(
        False,
        description="True if currently disabled (age < 65 and not OASI)",
    )
    has_esrd: Optional[bool] = Field(
        False,
        description="True if has End-Stage Renal Disease",
    )
    is_full_dual: Optional[bool] = Field(
        False,
        description="True if Full Benefit Dual eligible",
    )
    is_partial_dual: Optional[bool] = Field(
        False,
        description="True if Partial Benefit Dual eligible",
    )

    # Backwards compatibility aliases
    @property
    def dual_elgbl_cd(self) -> Optional[str]:
        """Alias for dual_status (backwards compatibility)."""
        return self.dual_status

    @property
    def orec(self) -> Optional[str]:
        """Alias for original_entitlement (backwards compatibility)."""
        return self.original_entitlement

    @property
    def crec(self) -> Optional[str]:
        """Alias for current_entitlement (backwards compatibility)."""
        return self.current_entitlement

    @property
    def new_enrollee(self) -> Optional[bool]:
        """Alias for is_new_enrollee (backwards compatibility)."""
        return self.is_new_enrollee

    @property
    def snp(self) -> Optional[bool]:
        """Alias for is_snp_member (backwards compatibility)."""
        return self.is_snp_member

    @property
    def low_income(self) -> Optional[bool]:
        """Alias for is_low_income (backwards compatibility)."""
        return self.is_low_income

    @property
    def lti(self) -> Optional[bool]:
        """Alias for is_institutionalized (backwards compatibility)."""
        return self.is_institutionalized

    @property
    def graft_months(self) -> Optional[int]:
        """Alias for months_since_transplant (backwards compatibility)."""
        return self.months_since_transplant

    @property
    def category(self) -> Optional[str]:
        """Alias for demographic_category (backwards compatibility)."""
        return self.demographic_category

    @property
    def non_aged(self) -> Optional[bool]:
        """Alias for is_under_65 (backwards compatibility)."""
        return self.is_under_65

    @property
    def orig_disabled(self) -> Optional[bool]:
        """Alias for was_originally_disabled (backwards compatibility)."""
        return self.was_originally_disabled

    @property
    def disabled(self) -> Optional[bool]:
        """Alias for is_currently_disabled (backwards compatibility)."""
        return self.is_currently_disabled

    @property
    def esrd(self) -> Optional[bool]:
        """Alias for has_esrd (backwards compatibility)."""
        return self.has_esrd

    @property
    def fbd(self) -> Optional[bool]:
        """Alias for is_full_dual (backwards compatibility)."""
        return self.is_full_dual

    @property
    def pbd(self) -> Optional[bool]:
        """Alias for is_partial_dual (backwards compatibility)."""
        return self.is_partial_dual


# =============================================================================
# Service-Level Data
# =============================================================================

class ServiceRecord(BaseModel):
    """
    Standardized service-level data extracted from healthcare claims.

    This model represents a single service line from either FHIR EOB resources
    or X12 837 claims, normalized to a common format.

    Attributes:
        claim_id: Unique claim identifier
        procedure_code: CPT/HCPCS procedure code
        ndc_code: National Drug Code (if applicable)
        linked_diagnoses: Diagnosis codes linked to this specific service
        claim_diagnoses: All diagnosis codes on the parent claim
        claim_type: Type of claim (NCH type code or 837I/837P)
        provider_taxonomy: Provider specialty/taxonomy code
        rendering_provider_npi: NPI of provider who rendered service
        billing_provider_npi: NPI of billing provider
        patient_id: Patient/beneficiary identifier
        facility_type_code: Facility type (first digit of TOB)
        service_type_code: Service classification (second digit of TOB)
        date_of_service: Service date (YYYY-MM-DD)
        place_of_service: Place of service code
        units: Number of service units
        modifiers: Procedure code modifiers
        allowed_amount: Allowed payment amount
    """

    claim_id: Optional[str] = None
    procedure_code: Optional[str] = None
    ndc_code: Optional[str] = None
    linked_diagnoses: List[str] = Field(default_factory=list)
    claim_diagnoses: List[str] = Field(default_factory=list)
    claim_type: Optional[str] = None
    provider_taxonomy: Optional[str] = None
    rendering_provider_npi: Optional[str] = None
    billing_provider_npi: Optional[str] = None
    patient_id: Optional[str] = None
    facility_type_code: Optional[str] = None
    service_type_code: Optional[str] = None
    date_of_service: Optional[str] = None
    place_of_service: Optional[str] = None
    units: Optional[float] = None
    modifiers: List[str] = Field(default_factory=list)
    allowed_amount: Optional[float] = None

    # Backwards compatibility aliases
    @property
    def linked_diagnosis_codes(self) -> List[str]:
        """Alias for linked_diagnoses (backwards compatibility)."""
        return self.linked_diagnoses

    @property
    def claim_diagnosis_codes(self) -> List[str]:
        """Alias for claim_diagnoses (backwards compatibility)."""
        return self.claim_diagnoses

    @property
    def provider_specialty(self) -> Optional[str]:
        """Alias for provider_taxonomy (backwards compatibility)."""
        return self.provider_taxonomy

    @property
    def performing_provider_npi(self) -> Optional[str]:
        """Alias for rendering_provider_npi (backwards compatibility)."""
        return self.rendering_provider_npi

    @property
    def facility_type(self) -> Optional[str]:
        """Alias for facility_type_code (backwards compatibility)."""
        return self.facility_type_code

    @property
    def service_type(self) -> Optional[str]:
        """Alias for service_type_code (backwards compatibility)."""
        return self.service_type_code

    @property
    def service_date(self) -> Optional[str]:
        """Alias for date_of_service (backwards compatibility)."""
        return self.date_of_service

    @property
    def ndc(self) -> Optional[str]:
        """Alias for ndc_code (backwards compatibility)."""
        return self.ndc_code

    @property
    def quantity(self) -> Optional[float]:
        """Alias for units (backwards compatibility)."""
        return self.units


# =============================================================================
# HCC Category Details
# =============================================================================

class HCCCategory(BaseModel):
    """
    Detailed information about a single HCC category.

    Attributes:
        code: HCC code (e.g., "18", "85")
        description: Human-readable description
        is_chronic: Whether this is a chronic condition
        coefficient: Applied coefficient value in RAF calculation
    """

    code: str = Field(..., description="HCC category code")
    description: Optional[str] = Field(None, description="Human-readable description")
    is_chronic: bool = Field(False, description="True if chronic condition")
    coefficient: Optional[float] = Field(None, description="Applied coefficient value")

    # Backwards compatibility
    @property
    def hcc(self) -> str:
        """Alias for code (backwards compatibility)."""
        return self.code

    @property
    def label(self) -> Optional[str]:
        """Alias for description (backwards compatibility)."""
        return self.description


# =============================================================================
# Risk Score Result
# =============================================================================

class RiskScore(BaseModel):
    """
    Comprehensive risk adjustment calculation results.

    This model contains the complete output of an HCC risk score calculation,
    including the final score, component breakdowns, applied coefficients,
    and all input data for full auditability.

    Attributes:
        risk_score: Final calculated RAF score
        demographic_score: Score component from demographics only
        chronic_score: Score component from chronic HCCs only
        condition_score: Score component from all HCCs
        payment_score: Payment-adjusted RAF score (with MACI, normalization, frailty)
        hcc_codes: List of active HCC category codes
        hcc_details: Detailed information for each HCC
        diagnosis_to_hcc: Mapping of HCC codes to source diagnosis codes
        applied_coefficients: All coefficients used in calculation
        disease_interactions: Disease interaction coefficients
        beneficiary: Beneficiary demographics used
        model: HCC model used for calculation
        model_version: Library version
        input_diagnoses: Original input diagnosis codes
        service_records: Processed service records (if applicable)
    """

    risk_score: float = Field(..., description="Final RAF score")
    demographic_score: float = Field(..., description="Demographics-only score component")
    chronic_score: float = Field(..., description="Chronic conditions score component")
    condition_score: float = Field(..., description="All HCC conditions score component")
    payment_score: float = Field(..., description="Payment-adjusted RAF score")
    hcc_codes: List[str] = Field(default_factory=list, description="Active HCC category codes")
    hcc_details: List[HCCCategory] = Field(default_factory=list, description="Detailed HCC information")
    diagnosis_to_hcc: Dict[str, Set[str]] = Field(default_factory=dict, description="HCC to diagnosis mapping")
    applied_coefficients: Dict[str, float] = Field(default_factory=dict, description="Applied model coefficients")
    disease_interactions: Dict[str, float] = Field(default_factory=dict, description="Disease interaction coefficients")
    beneficiary: Beneficiary = Field(..., description="Beneficiary demographics")
    model: ModelType = Field(..., description="HCC model identifier")
    model_version: str = Field(..., description="Library version")
    input_diagnoses: List[str] = Field(default_factory=list, description="Input diagnosis codes")
    service_records: Optional[List[ServiceRecord]] = Field(None, description="Processed service records")

    model_config = {"extra": "forbid", "validate_assignment": True}

    # Backwards compatibility aliases
    @property
    def risk_score_demographics(self) -> float:
        """Alias for demographic_score (backwards compatibility)."""
        return self.demographic_score

    @property
    def risk_score_chronic_only(self) -> float:
        """Alias for chronic_score (backwards compatibility)."""
        return self.chronic_score

    @property
    def risk_score_hcc(self) -> float:
        """Alias for condition_score (backwards compatibility)."""
        return self.condition_score

    @property
    def risk_score_payment(self) -> float:
        """Alias for payment_score (backwards compatibility)."""
        return self.payment_score

    @property
    def hcc_list(self) -> List[str]:
        """Alias for hcc_codes (backwards compatibility)."""
        return self.hcc_codes

    @property
    def cc_to_dx(self) -> Dict[str, Set[str]]:
        """Alias for diagnosis_to_hcc (backwards compatibility)."""
        return self.diagnosis_to_hcc

    @property
    def coefficients(self) -> Dict[str, float]:
        """Alias for applied_coefficients (backwards compatibility)."""
        return self.applied_coefficients

    @property
    def interactions(self) -> Dict[str, float]:
        """Alias for disease_interactions (backwards compatibility)."""
        return self.disease_interactions

    @property
    def demographics(self) -> Beneficiary:
        """Alias for beneficiary (backwards compatibility)."""
        return self.beneficiary

    @property
    def model_name(self) -> ModelType:
        """Alias for model (backwards compatibility)."""
        return self.model

    @property
    def version(self) -> str:
        """Alias for model_version (backwards compatibility)."""
        return self.model_version

    @property
    def diagnosis_codes(self) -> List[str]:
        """Alias for input_diagnoses (backwards compatibility)."""
        return self.input_diagnoses

    @property
    def service_level_data(self) -> Optional[List[ServiceRecord]]:
        """Alias for service_records (backwards compatibility)."""
        return self.service_records


# =============================================================================
# Enrollment Data (X12 834)
# =============================================================================

class CoveragePeriod(BaseModel):
    """
    A single health plan coverage period from X12 834 HD loop.

    Attributes:
        start_date: Coverage effective date (YYYY-MM-DD)
        end_date: Coverage termination date (YYYY-MM-DD)
        plan_code: Health plan code
        plan_status: Plan status code
        aid_codes: REF*CE composite value
    """

    start_date: Optional[str] = None
    end_date: Optional[str] = None
    plan_code: Optional[str] = None
    plan_status: Optional[str] = None
    aid_codes: Optional[str] = None

    def to_dict_with_dates(self, **kwargs) -> Dict[str, Any]:
        """Return dict with date fields as date objects."""
        data = self.model_dump(**kwargs)
        for field in ("start_date", "end_date"):
            if data.get(field):
                data[field] = date.fromisoformat(data[field])
        return data

    # Backwards compatibility
    @property
    def hcp_code(self) -> Optional[str]:
        """Alias for plan_code (backwards compatibility)."""
        return self.plan_code

    @property
    def hcp_status(self) -> Optional[str]:
        """Alias for plan_status (backwards compatibility)."""
        return self.plan_status


class EnrollmentRecord(BaseModel):
    """
    Enrollment and demographic data extracted from X12 834 transactions.

    This model captures all relevant fields for risk adjustment from 834 files,
    including dual eligibility detection, California DHCS Medi-Cal support,
    and coverage tracking.

    Attributes are organized into logical groups:
    - Header information (source, report date)
    - Member identifiers (member_id, MBI, Medicaid ID, etc.)
    - Name fields
    - Demographics (DOB, age, sex, race, language)
    - Address
    - Coverage tracking (maintenance type, dates)
    - Medicare/Medicaid status
    - State-specific fields (CA DHCS/FAME)
    - Risk adjustment fields (OREC, CREC, SNP, LTI)
    - Health plan information
    """

    # Header Info
    source: Optional[str] = None
    report_date: Optional[str] = None

    # Identifiers
    member_id: Optional[str] = None
    mbi: Optional[str] = None
    medicaid_id: Optional[str] = None
    hic: Optional[str] = None
    cin: Optional[str] = None
    cin_check_digit: Optional[str] = None

    # Name
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    middle_name: Optional[str] = None

    # Demographics
    dob: Optional[str] = None
    age: Optional[int] = None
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

    # Coverage tracking
    maintenance_type: Optional[str] = None
    maintenance_reason_code: Optional[str] = None
    benefit_status_code: Optional[str] = None
    coverage_start_date: Optional[str] = None
    coverage_end_date: Optional[str] = None

    # Medicare/Medicaid Status
    has_medicare: bool = False
    has_medicaid: bool = False
    dual_elgbl_cd: Optional[str] = None
    is_full_benefit_dual: bool = False
    is_partial_benefit_dual: bool = False
    medicare_status_code: Optional[str] = None
    medi_cal_aid_code: Optional[str] = None
    medi_cal_eligibility_status: Optional[str] = None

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

    # Risk Adjustment Fields
    orec: Optional[str] = None
    crec: Optional[str] = None
    snp: bool = False
    low_income: bool = False
    lti: bool = False
    new_enrollee: bool = False

    # Health Plan Info
    hcp_code: Optional[str] = None
    hcp_status: Optional[str] = None
    amount_qualifier: Optional[str] = None
    amount: Optional[float] = None

    # Coverage History
    hcp_history: List[CoveragePeriod] = Field(default_factory=list)

    def to_dict_with_dates(self, **kwargs) -> Dict[str, Any]:
        """Return dict with all date fields as date objects."""
        data = self.model_dump(**kwargs)

        date_fields = (
            "report_date", "dob", "death_date", "coverage_start_date",
            "coverage_end_date", "fame_card_issue_date",
            "fame_redetermination_date", "fame_death_date",
        )
        for field in date_fields:
            if data.get(field):
                data[field] = date.fromisoformat(data[field])

        if data.get("hcp_history"):
            for period in data["hcp_history"]:
                for field in ("start_date", "end_date"):
                    if period.get(field):
                        period[field] = date.fromisoformat(period[field])

        return data


# =============================================================================
# Backwards Compatibility Aliases
# =============================================================================

# Type aliases for old names
Demographics = Beneficiary
ServiceLevelData = ServiceRecord
RAFResult = RiskScore
HCCDetail = HCCCategory
ModelName = ModelType
PrefixOverride = CoefficientPrefix
HCPCoveragePeriod = CoveragePeriod
EnrollmentData = EnrollmentRecord

# Filename type aliases
ProcFilteringFilename = ProcedureFilterFile
DxCCMappingFilename = DiagnosisMappingFile
HierarchiesFilename = HierarchyFile
IsChronicFilename = ChronicConditionFile
CoefficientsFilename = CoefficientFile
