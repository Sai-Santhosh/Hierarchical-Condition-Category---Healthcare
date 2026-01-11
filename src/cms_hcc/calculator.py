"""
Risk Adjustment Calculator
==========================

Main entry point for HCC risk score calculations. The RiskCalculator class
provides a unified interface for processing various healthcare data sources
and computing CMS-HCC risk adjustment factor (RAF) scores.

Example:
    >>> from cms_hcc import RiskCalculator, Beneficiary
    >>> calculator = RiskCalculator(model="CMS-HCC Model V28")
    >>> beneficiary = Beneficiary(age=67, sex="F")
    >>> result = calculator.calculate(["E11.9", "I10"], beneficiary)
    >>> print(f"Risk Score: {result.risk_score:.3f}")
"""

from typing import List, Dict, Any, Union, Optional, Iterable

from cms_hcc.schemas import (
    Beneficiary,
    ServiceRecord,
    RiskScore,
    ModelType,
    CoefficientPrefix,
    ProcedureFilterFile,
    DiagnosisMappingFile,
    HierarchyFile,
    ChronicConditionFile,
    CoefficientFile,
)
from cms_hcc.extractors import extract_services_batch
from cms_hcc.filters import filter_eligible_claims
from cms_hcc.models import compute_risk_score
from cms_hcc.loaders import (
    load_procedure_filter,
    load_diagnosis_mapping,
    load_hierarchy_rules,
    load_chronic_indicators,
    load_coefficients,
)


class RiskCalculator:
    """
    Main calculator for HCC risk adjustment scores.

    This class integrates extraction, filtering, and calculation components
    to provide a complete risk adjustment solution. It supports multiple
    input formats including FHIR EOB resources, X12 837 claims, and
    direct diagnosis code lists.

    Attributes:
        model: The HCC model used for calculations
        apply_claim_filter: Whether to filter claims by CMS eligibility rules
        procedure_codes: Set of eligible CPT/HCPCS codes for filtering
        diagnosis_mapping: ICD-10 to HCC mapping dictionary
        hierarchy_rules: HCC hierarchy rules dictionary
        chronic_indicators: HCC chronic condition indicators
        coefficient_values: Model coefficient values

    Example:
        >>> calculator = RiskCalculator(
        ...     model="CMS-HCC Model V28",
        ...     apply_claim_filter=True,
        ... )
        >>> result = calculator.calculate(
        ...     diagnosis_codes=["E11.9", "I10"],
        ...     beneficiary=Beneficiary(age=70, sex="M"),
        ... )
        >>> print(f"Score: {result.risk_score:.3f}")
    """

    def __init__(
        self,
        model: ModelType = "CMS-HCC Model V28",
        apply_claim_filter: bool = True,
        procedure_filter_file: ProcedureFilterFile = "ra_eligible_cpt_hcpcs_2026.csv",
        diagnosis_mapping_file: DiagnosisMappingFile = "ra_dx_to_cc_2026.csv",
        hierarchy_file: HierarchyFile = "ra_hierarchies_2026.csv",
        chronic_file: ChronicConditionFile = "hcc_is_chronic.csv",
        coefficient_file: CoefficientFile = "ra_coefficients_2026.csv",
    ) -> None:
        """
        Initialize the RiskCalculator.

        Args:
            model: HCC model to use for calculations. Default is V28.
            apply_claim_filter: Whether to apply CMS claim filtering rules.
            procedure_filter_file: Path to CPT/HCPCS filter file.
            diagnosis_mapping_file: Path to ICD-10 to HCC mapping file.
            hierarchy_file: Path to HCC hierarchy rules file.
            chronic_file: Path to chronic condition indicators file.
            coefficient_file: Path to model coefficients file.
        """
        self.model = model
        self.apply_claim_filter = apply_claim_filter

        # Store file paths for reference
        self._procedure_filter_file = procedure_filter_file
        self._diagnosis_mapping_file = diagnosis_mapping_file
        self._hierarchy_file = hierarchy_file
        self._chronic_file = chronic_file
        self._coefficient_file = coefficient_file

        # Load reference data files
        self.procedure_codes = load_procedure_filter(procedure_filter_file)
        self.diagnosis_mapping = load_diagnosis_mapping(diagnosis_mapping_file)
        self.hierarchy_rules = load_hierarchy_rules(hierarchy_file)
        self.chronic_indicators = load_chronic_indicators(chronic_file)
        self.coefficient_values = load_coefficients(coefficient_file)

    # =========================================================================
    # Backwards Compatibility Properties
    # =========================================================================

    @property
    def filter_claims(self) -> bool:
        """Alias for apply_claim_filter (backwards compatibility)."""
        return self.apply_claim_filter

    @property
    def model_name(self) -> ModelType:
        """Alias for model (backwards compatibility)."""
        return self.model

    @property
    def professional_cpt(self):
        """Alias for procedure_codes (backwards compatibility)."""
        return self.procedure_codes

    @property
    def dx_to_cc_mapping(self):
        """Alias for diagnosis_mapping (backwards compatibility)."""
        return self.diagnosis_mapping

    @property
    def hierarchies_mapping(self):
        """Alias for hierarchy_rules (backwards compatibility)."""
        return self.hierarchy_rules

    @property
    def is_chronic_mapping(self):
        """Alias for chronic_indicators (backwards compatibility)."""
        return self.chronic_indicators

    @property
    def coefficients_mapping(self):
        """Alias for coefficient_values (backwards compatibility)."""
        return self.coefficient_values

    # =========================================================================
    # Internal Methods
    # =========================================================================

    def _normalize_beneficiary(
        self, beneficiary: Union[Beneficiary, Dict[str, Any]]
    ) -> Beneficiary:
        """Convert beneficiary dict to Beneficiary object if needed."""
        if isinstance(beneficiary, Beneficiary):
            return beneficiary
        return Beneficiary(**beneficiary)

    def _compute_from_diagnoses(
        self,
        diagnosis_codes: List[str],
        beneficiary: Beneficiary,
        coefficient_prefix: Optional[CoefficientPrefix] = None,
        coding_intensity_adjustment: float = 0.0,
        normalization_factor: float = 1.0,
        frailty_adjustment: float = 0.0,
    ) -> RiskScore:
        """Compute RAF score from diagnoses and demographics."""
        return compute_risk_score(
            diagnosis_codes=diagnosis_codes,
            model=self.model,
            age=beneficiary.age,
            sex=beneficiary.sex,
            dual_status=beneficiary.dual_status,
            original_entitlement=beneficiary.original_entitlement,
            current_entitlement=beneficiary.current_entitlement,
            is_new_enrollee=beneficiary.is_new_enrollee,
            is_snp_member=beneficiary.is_snp_member,
            is_low_income=beneficiary.is_low_income,
            is_institutionalized=beneficiary.is_institutionalized,
            months_since_transplant=beneficiary.months_since_transplant,
            diagnosis_mapping=self.diagnosis_mapping,
            chronic_indicators=self.chronic_indicators,
            hierarchy_rules=self.hierarchy_rules,
            coefficient_values=self.coefficient_values,
            coefficient_prefix=coefficient_prefix,
            coding_intensity_adjustment=coding_intensity_adjustment,
            normalization_factor=normalization_factor,
            frailty_adjustment=frailty_adjustment,
        )

    def _extract_unique_diagnoses(
        self, service_records: List[ServiceRecord]
    ) -> List[str]:
        """Extract unique diagnosis codes from service records."""
        diagnoses = set()
        for record in service_records:
            diagnoses.update(record.claim_diagnoses)
        return list(diagnoses)

    # =========================================================================
    # Public API Methods
    # =========================================================================

    def calculate(
        self,
        diagnosis_codes: Iterable[str],
        beneficiary: Union[Beneficiary, Dict[str, Any]],
        coefficient_prefix: Optional[CoefficientPrefix] = None,
        coding_intensity_adjustment: float = 0.0,
        normalization_factor: float = 1.0,
        frailty_adjustment: float = 0.0,
    ) -> RiskScore:
        """
        Calculate RAF score from diagnosis codes.

        This is the simplest method for risk calculation when you already
        have a list of ICD-10 diagnosis codes and beneficiary demographics.

        Args:
            diagnosis_codes: ICD-10 diagnosis codes (list, tuple, or any iterable)
            beneficiary: Beneficiary demographics (Beneficiary object or dict)
            coefficient_prefix: Optional manual coefficient prefix override
            coding_intensity_adjustment: MACI adjustment (0.0-1.0, e.g., 0.059 for 5.9%)
            normalization_factor: Normalization factor (e.g., 1.015)
            frailty_adjustment: Frailty score adjustment

        Returns:
            RiskScore with calculated scores and detailed breakdown

        Example:
            >>> result = calculator.calculate(
            ...     diagnosis_codes=["E11.9", "I10", "N18.3"],
            ...     beneficiary=Beneficiary(age=70, sex="M"),
            ... )
            >>> print(f"Risk Score: {result.risk_score:.3f}")
            >>> print(f"HCCs: {result.hcc_codes}")
        """
        # Normalize inputs
        diagnosis_list = list(diagnosis_codes) if diagnosis_codes else []
        normalized_beneficiary = self._normalize_beneficiary(beneficiary)

        return self._compute_from_diagnoses(
            diagnosis_codes=diagnosis_list,
            beneficiary=normalized_beneficiary,
            coefficient_prefix=coefficient_prefix,
            coding_intensity_adjustment=coding_intensity_adjustment,
            normalization_factor=normalization_factor,
            frailty_adjustment=frailty_adjustment,
        )

    def calculate_from_claims(
        self,
        fhir_eob_list: List[Dict[str, Any]],
        beneficiary: Union[Beneficiary, Dict[str, Any]],
        coefficient_prefix: Optional[CoefficientPrefix] = None,
        coding_intensity_adjustment: float = 0.0,
        normalization_factor: float = 1.0,
        frailty_adjustment: float = 0.0,
    ) -> RiskScore:
        """
        Calculate RAF score from FHIR ExplanationOfBenefit resources.

        Processes FHIR EOB resources (e.g., from CMS Blue Button 2.0 or BCDA API),
        applies optional claim filtering, and calculates the risk score.

        Args:
            fhir_eob_list: List of FHIR EOB resource dictionaries
            beneficiary: Beneficiary demographics
            coefficient_prefix: Optional manual coefficient prefix override
            coding_intensity_adjustment: MACI adjustment
            normalization_factor: Normalization factor
            frailty_adjustment: Frailty score adjustment

        Returns:
            RiskScore with service-level data included

        Example:
            >>> eob_resources = get_eob_from_bcda_api()
            >>> result = calculator.calculate_from_claims(
            ...     fhir_eob_list=eob_resources,
            ...     beneficiary=Beneficiary(age=68, sex="F"),
            ... )
        """
        if not isinstance(fhir_eob_list, list):
            raise ValueError("fhir_eob_list must be a list; pass empty list if no data")

        normalized_beneficiary = self._normalize_beneficiary(beneficiary)

        # Extract service-level data from FHIR resources
        service_records = extract_services_batch(fhir_eob_list, format="fhir")

        # Apply claim filtering if enabled
        if self.apply_claim_filter:
            service_records = filter_eligible_claims(
                service_records,
                eligible_procedure_codes=self.procedure_codes,
            )

        # Calculate RAF score
        unique_diagnoses = self._extract_unique_diagnoses(service_records)
        result = self._compute_from_diagnoses(
            diagnosis_codes=unique_diagnoses,
            beneficiary=normalized_beneficiary,
            coefficient_prefix=coefficient_prefix,
            coding_intensity_adjustment=coding_intensity_adjustment,
            normalization_factor=normalization_factor,
            frailty_adjustment=frailty_adjustment,
        )

        # Include service records in result
        return result.model_copy(update={"service_records": service_records})

    def calculate_from_services(
        self,
        service_records: List[Union[ServiceRecord, Dict[str, Any]]],
        beneficiary: Union[Beneficiary, Dict[str, Any]],
        coefficient_prefix: Optional[CoefficientPrefix] = None,
        coding_intensity_adjustment: float = 0.0,
        normalization_factor: float = 1.0,
        frailty_adjustment: float = 0.0,
    ) -> RiskScore:
        """
        Calculate RAF score from service-level data.

        Accepts pre-extracted service records (from 837 claims or other sources)
        and calculates the risk score after optional filtering.

        Args:
            service_records: List of ServiceRecord objects or dicts
            beneficiary: Beneficiary demographics
            coefficient_prefix: Optional manual coefficient prefix override
            coding_intensity_adjustment: MACI adjustment
            normalization_factor: Normalization factor
            frailty_adjustment: Frailty score adjustment

        Returns:
            RiskScore with service-level data included

        Example:
            >>> from cms_hcc import extract_services, load_x12_837_sample
            >>> x12_data = load_x12_837_sample(0)
            >>> services = extract_services(x12_data, format="837")
            >>> result = calculator.calculate_from_services(
            ...     service_records=services,
            ...     beneficiary=Beneficiary(age=72, sex="M"),
            ... )
        """
        if not isinstance(service_records, list):
            raise ValueError("service_records must be a list")

        normalized_beneficiary = self._normalize_beneficiary(beneficiary)

        # Normalize service records
        normalized_records = []
        for idx, record in enumerate(service_records):
            try:
                if isinstance(record, dict):
                    normalized_records.append(ServiceRecord(**record))
                elif isinstance(record, ServiceRecord):
                    normalized_records.append(record)
                else:
                    raise TypeError("Service record must be dict or ServiceRecord")
            except (KeyError, TypeError, ValueError) as e:
                raise ValueError(
                    f"Invalid service record at index {idx}: {e}. "
                    "Required fields: claim_type, claim_diagnoses, procedure_code, date_of_service"
                )

        # Apply claim filtering if enabled
        if self.apply_claim_filter:
            normalized_records = filter_eligible_claims(
                normalized_records,
                eligible_procedure_codes=self.procedure_codes,
            )

        # Calculate RAF score
        unique_diagnoses = self._extract_unique_diagnoses(normalized_records)
        result = self._compute_from_diagnoses(
            diagnosis_codes=unique_diagnoses,
            beneficiary=normalized_beneficiary,
            coefficient_prefix=coefficient_prefix,
            coding_intensity_adjustment=coding_intensity_adjustment,
            normalization_factor=normalization_factor,
            frailty_adjustment=frailty_adjustment,
        )

        # Include service records in result
        return result.model_copy(update={"service_records": normalized_records})

    # =========================================================================
    # Backwards Compatibility Methods
    # =========================================================================

    def _ensure_demographics(
        self, demographics: Union[Beneficiary, Dict[str, Any]]
    ) -> Beneficiary:
        """Alias for _normalize_beneficiary (backwards compatibility)."""
        return self._normalize_beneficiary(demographics)

    def run(
        self,
        eob_list: List[Dict[str, Any]],
        demographics: Union[Beneficiary, Dict[str, Any]],
        prefix_override: Optional[CoefficientPrefix] = None,
        maci: float = 0.0,
        norm_factor: float = 1.0,
        frailty_score: float = 0.0,
    ) -> RiskScore:
        """Backwards-compatible alias for calculate_from_claims."""
        return self.calculate_from_claims(
            fhir_eob_list=eob_list,
            beneficiary=demographics,
            coefficient_prefix=prefix_override,
            coding_intensity_adjustment=maci,
            normalization_factor=norm_factor,
            frailty_adjustment=frailty_score,
        )

    def run_from_service_data(
        self,
        service_data: List[Union[ServiceRecord, Dict[str, Any]]],
        demographics: Union[Beneficiary, Dict[str, Any]],
        prefix_override: Optional[CoefficientPrefix] = None,
        maci: float = 0.0,
        norm_factor: float = 1.0,
        frailty_score: float = 0.0,
    ) -> RiskScore:
        """Backwards-compatible alias for calculate_from_services."""
        return self.calculate_from_services(
            service_records=service_data,
            beneficiary=demographics,
            coefficient_prefix=prefix_override,
            coding_intensity_adjustment=maci,
            normalization_factor=norm_factor,
            frailty_adjustment=frailty_score,
        )

    def calculate_from_diagnosis(
        self,
        diagnosis_codes: Iterable[str],
        demographics: Union[Beneficiary, Dict[str, Any]],
        prefix_override: Optional[CoefficientPrefix] = None,
        maci: float = 0.0,
        norm_factor: float = 1.0,
        frailty_score: float = 0.0,
    ) -> RiskScore:
        """Backwards-compatible alias for calculate."""
        return self.calculate(
            diagnosis_codes=diagnosis_codes,
            beneficiary=demographics,
            coefficient_prefix=prefix_override,
            coding_intensity_adjustment=maci,
            normalization_factor=norm_factor,
            frailty_adjustment=frailty_score,
        )


# =============================================================================
# Backwards Compatibility Alias
# =============================================================================

HCCInFHIR = RiskCalculator
"""Backwards-compatible alias for RiskCalculator."""
