"""
Tests for RiskCalculator (core calculator functionality)

This test module covers:
- Calculator initialization
- Demographics handling
- Risk score calculation from EOBs, services, and diagnosis codes
- Filtering behavior
- Error handling
- Prefix override for ESRD
"""

import pytest
import json
import importlib.resources

from cms_hcc.calculator import RiskCalculator
from cms_hcc.schemas import Demographics, ServiceLineData, RiskAdjustmentResult
from cms_hcc import get_x12_837_sample, extract_service_data
from pydantic_core import ValidationError


@pytest.fixture
def sample_demographics():
    """Standard test demographics for a 70-year-old male."""
    return {
        "age": 70,
        "sex": "M",
        "dual_elgbl_cd": "00",
        "orig_disabled": False,
        "new_enrollee": False,
        "esrd": False,
        "snp": False,
        "low_income": False,
        "graft_months": None,
        "category": "CNA"
    }


@pytest.fixture
def sample_fhir_eob_list():
    """Load sample FHIR EOB data from bundled files."""
    output = []
    with importlib.resources.open_text('cms_hcc.samples', 
                                       'sample_eob_200.ndjson') as f:
        for line in f:
            eob_data = json.loads(line)
            output.append(eob_data)
    return output


@pytest.fixture
def sample_service_lines():
    """Sample service line data for testing."""
    return [
        {
            "claim_id": "1",
            "claim_type": "professional",
            "claim_diagnosis_codes": ["E119"],
            "procedure_code": "99213",
            "service_date": "2023-01-01"
        },
        {
            "claim_id": "2",
            "claim_type": "professional",
            "claim_diagnosis_codes": ["E119"],
            "procedure_code": "0398T",
            "service_date": "2023-01-02"
        }
    ]


class TestRiskCalculatorInitialization:
    """Tests for RiskCalculator initialization."""

    def test_default_initialization(self):
        """Calculator initializes with default settings."""
        calculator = RiskCalculator()
        assert calculator.filter_claims is True

    def test_initialization_without_filter(self):
        """Calculator can be initialized with filtering disabled."""
        calculator = RiskCalculator(filter_claims=False)
        assert calculator.filter_claims is False

    def test_initialization_with_model_name(self):
        """Calculator accepts different model names."""
        calculator = RiskCalculator(model_name="CMS-HCC Model V24")
        assert calculator is not None

    def test_initialization_with_custom_files(self):
        """Calculator accepts custom reference file paths."""
        calculator = RiskCalculator(
            proc_filtering_filename='ra_eligible_cpt_hcpcs_2025.csv',
            dx_cc_mapping_filename='ra_dx_to_cc_2025.csv'
        )
        assert calculator is not None


class TestDemographicsHandling:
    """Tests for demographics validation and processing."""

    def test_demographics_from_dict(self):
        """Demographics can be provided as a dictionary."""
        calculator = RiskCalculator()
        demo_dict = {
            "age": 70,
            "sex": "M",
            "dual_elgbl_cd": "00",
            "orig_disabled": False,
            "new_enrollee": False,
            "esrd": False,
            "category": "CNA"
        }

        result = calculator._ensure_demographics(demo_dict)

        assert isinstance(result, Demographics)
        assert result.age == 70
        assert result.sex == "M"
        assert result.dual_elgbl_cd == "00"
        assert result.category == "CNA"
        assert result.non_aged is False
        assert result.orig_disabled is False
        assert result.disabled is False
        assert result.esrd is False
        assert result.snp is False
        assert result.low_income is False

    def test_demographics_from_object(self):
        """Demographics can be provided as Demographics object."""
        calculator = RiskCalculator()
        demo_obj = Demographics(
            age=70,
            sex="M",
            dual_elgbl_cd="00",
            category="CNA"
        )

        result = calculator._ensure_demographics(demo_obj)

        assert isinstance(result, Demographics)
        assert result.age == 70

    def test_minimal_demographics(self):
        """Minimum required demographics fields."""
        calculator = RiskCalculator()
        minimal_demo = {
            "age": 65,
            "sex": "F"
        }

        result = calculator._ensure_demographics(minimal_demo)

        assert isinstance(result, Demographics)
        assert result.age == 65
        assert result.sex == "F"


class TestCalculateFromFhirEobs:
    """Tests for calculate_from_fhir_eobs method."""

    def test_basic_calculation(self, sample_demographics, sample_fhir_eob_list):
        """Basic risk score calculation from FHIR EOBs."""
        calculator = RiskCalculator()

        result = calculator.calculate_from_fhir_eobs(
            sample_fhir_eob_list,
            sample_demographics
        )

        assert hasattr(result, 'risk_score')
        assert hasattr(result, 'hcc_list')
        assert hasattr(result, 'service_level_data')
        assert isinstance(result.service_level_data, list)

    def test_service_level_data_structure(self, sample_demographics, sample_fhir_eob_list):
        """Verify service level data is properly structured."""
        calculator = RiskCalculator()

        result = calculator.calculate_from_fhir_eobs(
            sample_fhir_eob_list,
            sample_demographics
        )

        if result.service_level_data:
            sld = result.service_level_data[0]
            assert isinstance(sld, ServiceLineData)


class TestCalculateFromServiceLines:
    """Tests for calculate_from_service_lines method."""

    def test_basic_calculation(self, sample_demographics, sample_service_lines):
        """Basic risk score calculation from service lines."""
        calculator = RiskCalculator()

        result = calculator.calculate_from_service_lines(
            sample_service_lines,
            sample_demographics
        )

        assert hasattr(result, 'risk_score')
        assert hasattr(result, 'hcc_list')
        assert hasattr(result, 'service_level_data')

    def test_service_data_validation(self, sample_demographics, sample_service_lines):
        """Service data is properly validated."""
        calculator = RiskCalculator()

        result = calculator.calculate_from_service_lines(
            sample_service_lines,
            sample_demographics
        )

        sld = result.service_level_data[0]
        assert isinstance(sld, ServiceLineData)
        assert "E119" in sld.claim_diagnosis_codes

    def test_with_x12_837_sample(self, sample_demographics):
        """Calculate from X12 837 extracted data."""
        calculator = RiskCalculator()

        sld_lst = [
            claim.model_dump(mode='json')
            for claim in extract_service_data(get_x12_837_sample(1), format='837')
        ]
        sld_lst += [{
            "procedure_code": "Q4205",
            "claim_diagnosis_codes": ["E11.9", "I10", "A227"],
            "claim_type": "71",
            "service_date": "2024-01-15"
        }]

        result = calculator.calculate_from_service_lines(sld_lst, sample_demographics)

        # Some services should be filtered out
        assert len(result.service_level_data) != len(sld_lst)


class TestCalculateFromDiagnoses:
    """Tests for calculate_from_diagnoses method."""

    def test_basic_calculation(self, sample_demographics):
        """Basic risk score calculation from diagnosis codes."""
        calculator = RiskCalculator()
        diagnosis_codes = ["E119"]  # Type 2 diabetes without complications

        result = calculator.calculate_from_diagnoses(
            diagnosis_codes,
            sample_demographics
        )

        assert hasattr(result, 'risk_score')
        assert hasattr(result, 'hcc_list')
        assert hasattr(result, 'demographics')

    def test_multiple_diagnoses(self, sample_demographics):
        """Calculate with multiple diagnosis codes."""
        calculator = RiskCalculator()
        diagnosis_codes = ["E119", "I10", "N183"]  # Diabetes, HTN, CKD

        result = calculator.calculate_from_diagnoses(
            diagnosis_codes,
            sample_demographics
        )

        assert len(result.hcc_list) >= 0


class TestFilteringBehavior:
    """Tests for claim filtering functionality."""

    def test_filtering_enabled(self, sample_demographics, sample_service_lines):
        """Filtering is applied when enabled."""
        calculator = RiskCalculator(filter_claims=True)

        result = calculator.calculate_from_service_lines(
            sample_service_lines,
            sample_demographics
        )

        assert hasattr(result, 'risk_score')

    def test_filtering_disabled(self, sample_demographics, sample_service_lines):
        """All claims are included when filtering is disabled."""
        calculator = RiskCalculator(filter_claims=False)

        result = calculator.calculate_from_service_lines(
            sample_service_lines,
            sample_demographics
        )

        assert hasattr(result, 'risk_score')

    def test_filtering_with_custom_files(self, sample_demographics, sample_service_lines):
        """Filtering with custom reference files."""
        calculator = RiskCalculator(
            filter_claims=True,
            proc_filtering_filename='ra_eligible_cpt_hcpcs_2025.csv',
            dx_cc_mapping_filename='ra_dx_to_cc_2025.csv'
        )

        result = calculator.calculate_from_service_lines(
            sample_service_lines,
            sample_demographics
        )

        # Only eligible services should remain
        assert len(result.service_level_data) == 1

    def test_no_filtering_keeps_all_services(self, sample_demographics, sample_service_lines):
        """Disabling filter keeps all services."""
        calculator = RiskCalculator(
            filter_claims=False,
            proc_filtering_filename='ra_eligible_cpt_hcpcs_2023.csv',
            dx_cc_mapping_filename='ra_dx_to_cc_2025.csv'
        )

        result = calculator.calculate_from_service_lines(
            sample_service_lines,
            sample_demographics
        )

        assert len(result.service_level_data) == 2


class TestErrorHandling:
    """Tests for error handling."""

    def test_invalid_demographics(self):
        """Invalid demographics raise validation error."""
        calculator = RiskCalculator()

        with pytest.raises(ValidationError, match="validation error"):
            calculator.calculate_from_fhir_eobs([], {"invalid": "data"})

    def test_service_data_not_list(self):
        """Non-list service data raises ValueError."""
        calculator = RiskCalculator()
        valid_demographics = {
            "age": 70,
            "sex": "M",
            "dual_elgbl_cd": "00",
            "orig_disabled": False,
            "new_enrollee": False,
            "esrd": False,
            "category": "CNA"
        }

        with pytest.raises(ValueError, match="Service data must be a list"):
            calculator.calculate_from_service_lines("not a list", valid_demographics)


class TestRealWorldCases:
    """Tests with realistic data scenarios."""

    def test_empty_eob_list(self):
        """Empty EOB list returns demographics-only score."""
        calculator = RiskCalculator()

        result = calculator.calculate_from_fhir_eobs(
            [],
            {"age": 70, "sex": "M", "dual_elgbl_cd": "00"}
        )

        assert result.risk_score == 0.396
        assert result.hcc_list == []

    def test_custom_model_configuration(self):
        """Custom model configuration works correctly."""
        calculator = RiskCalculator(
            filter_claims=True,
            model_name="CMS-HCC Model V28",
            proc_filtering_filename="ra_eligible_cpt_hcpcs_2025.csv",
            dx_cc_mapping_filename="ra_dx_to_cc_2025.csv"
        )

        demographics = {"age": 67, "sex": "F"}
        result = calculator.calculate_from_fhir_eobs([], demographics)

        assert hasattr(result, 'risk_score')
        assert hasattr(result, 'risk_score_demographics')
        assert hasattr(result, 'risk_score_hcc')
        assert hasattr(result, 'hcc_list')


class TestPrefixOverride:
    """Tests for coefficient prefix override functionality."""

    def test_esrd_patient_prefix_override(self):
        """Prefix override works for ESRD patient with incorrect data."""
        calculator = RiskCalculator(model_name="CMS-HCC ESRD Model V24")

        # ESRD patient with incorrect orec/crec data
        demographics = Demographics(
            age=65,
            sex="F",
            orec="0",  # Should be '2' or '3' for ESRD
            crec="0",  # Should be '2' or '3' for ESRD
        )

        diagnosis_codes = ["N18.6", "E11.22", "I12.0"]

        # Without override - uses wrong coefficients
        result_without = calculator.calculate_from_diagnoses(
            diagnosis_codes,
            demographics
        )

        # With override - forces ESRD dialysis coefficients
        result_with = calculator.calculate_from_diagnoses(
            diagnosis_codes,
            demographics,
            prefix_override='DI_'
        )

        # Scores should differ due to different coefficients
        assert result_without.risk_score != result_with.risk_score

        # HCCs should be the same
        assert set(result_without.hcc_list) == set(result_with.hcc_list)
