"""
Tests for X12 834 Enrollment Extractor

This test module covers:
- Date parsing and age calculation utilities
- Dual eligibility code mapping
- Enrollment extraction from 834 files
- Medicaid loss detection
- Demographics conversion
- CA DHCS PACE sample files
"""

import pytest
from datetime import date, timedelta
from pathlib import Path

from cms_hcc.extractors.x12_834 import (
    parse_x12_834_enrollment,
    convert_enrollment_to_demographics,
    check_medicaid_loss,
    is_medicaid_terminated,
    get_medicaid_status_summary,
    parse_date,
    calculate_age,
    determine_dual_status,
    classify_dual_benefit_level,
    is_new_enrollee,
    X12MemberContext
)
from cms_hcc.constants import (
    map_medicare_status_to_dual_code,
    map_aid_code_to_dual_status,
    NON_DUAL_CODE
)
from cms_hcc.schemas import EnrollmentRecord


# Sample file paths
SAMPLE_834_PATH = Path(__file__).parent.parent / "src" / "cms_hcc" / "samples" / "sample_834_01.txt"
SAMPLE_834_02_PATH = Path(__file__).parent.parent / "src" / "cms_hcc" / "samples" / "sample_834_02.txt"
SAMPLE_834_03_PATH = Path(__file__).parent.parent / "src" / "cms_hcc" / "samples" / "sample_834_03.txt"
SAMPLE_834_04_PATH = Path(__file__).parent.parent / "src" / "cms_hcc" / "samples" / "sample_834_04.txt"
SAMPLE_834_05_PATH = Path(__file__).parent.parent / "src" / "cms_hcc" / "samples" / "sample_834_05.txt"
SAMPLE_834_06_PATH = Path(__file__).parent.parent / "src" / "cms_hcc" / "samples" / "sample_834_06.txt"


# =============================================================================
# Utility Function Tests
# =============================================================================

class TestParseDate:
    """Tests for date parsing utility."""

    def test_valid_date(self):
        assert parse_date("20250108") == "2025-01-08"

    def test_another_valid_date(self):
        assert parse_date("19550315") == "1955-03-15"

    def test_invalid_string(self):
        assert parse_date("invalid") is None

    def test_too_long(self):
        assert parse_date("999999999") is None

    def test_empty_string(self):
        assert parse_date("") is None


class TestCalculateAge:
    """Tests for age calculation utility."""

    def test_with_reference_date(self):
        age = calculate_age("1955-03-15", "2025-01-08")
        assert age == 69

    def test_another_age(self):
        age = calculate_age("1960-08-22", "2025-01-08")
        assert age == 64

    def test_invalid_date(self):
        assert calculate_age("invalid") is None

    def test_none_input(self):
        assert calculate_age(None) is None


# =============================================================================
# Dual Eligibility Mapping Tests
# =============================================================================

class TestMedicareStatusMapping:
    """Tests for Medicare status to dual code mapping."""

    def test_qmb(self):
        assert map_medicare_status_to_dual_code("QMB") == "01"

    def test_qmb_plus(self):
        assert map_medicare_status_to_dual_code("QMBPLUS") == "02"

    def test_qmb_plus_alternative(self):
        assert map_medicare_status_to_dual_code("QMB+") == "02"

    def test_slmb(self):
        assert map_medicare_status_to_dual_code("SLMB") == "03"

    def test_slmb_plus(self):
        assert map_medicare_status_to_dual_code("SLMBPLUS") == "04"

    def test_slmb_plus_alternative(self):
        assert map_medicare_status_to_dual_code("SLMB+") == "04"

    def test_qi(self):
        assert map_medicare_status_to_dual_code("QI") == "06"

    def test_qdwi(self):
        assert map_medicare_status_to_dual_code("QDWI") == "05"

    def test_fbde(self):
        assert map_medicare_status_to_dual_code("FBDE") == "08"

    def test_invalid(self):
        assert map_medicare_status_to_dual_code("INVALID") == NON_DUAL_CODE

    def test_none(self):
        assert map_medicare_status_to_dual_code(None) == NON_DUAL_CODE


class TestAidCodeMapping:
    """Tests for California Medi-Cal aid code mapping."""

    def test_full_benefit_dual_aged(self):
        assert map_aid_code_to_dual_status("4N") == "02"

    def test_full_benefit_dual_disabled(self):
        assert map_aid_code_to_dual_status("4P") == "02"

    def test_slmb_plus_aged(self):
        assert map_aid_code_to_dual_status("5B") == "04"

    def test_slmb_plus_disabled(self):
        assert map_aid_code_to_dual_status("5D") == "04"

    def test_partial_qmb_only_aged(self):
        assert map_aid_code_to_dual_status("4M") == "01"

    def test_partial_qmb_only_disabled(self):
        assert map_aid_code_to_dual_status("4O") == "01"

    def test_slmb_only_aged(self):
        assert map_aid_code_to_dual_status("5A") == "03"

    def test_slmb_only_disabled(self):
        assert map_aid_code_to_dual_status("5C") == "03"

    def test_qi_aged(self):
        assert map_aid_code_to_dual_status("5E") == "06"

    def test_qi_disabled(self):
        assert map_aid_code_to_dual_status("5F") == "06"

    def test_invalid(self):
        assert map_aid_code_to_dual_status("XX") == NON_DUAL_CODE

    def test_none(self):
        assert map_aid_code_to_dual_status(None) == NON_DUAL_CODE


class TestDualBenefitClassification:
    """Tests for Full vs Partial Benefit Dual classification."""

    def test_full_benefit_02(self):
        is_fbd, is_pbd = classify_dual_benefit_level("02")
        assert is_fbd is True
        assert is_pbd is False

    def test_full_benefit_04(self):
        is_fbd, is_pbd = classify_dual_benefit_level("04")
        assert is_fbd is True
        assert is_pbd is False

    def test_full_benefit_08(self):
        is_fbd, is_pbd = classify_dual_benefit_level("08")
        assert is_fbd is True
        assert is_pbd is False

    def test_partial_benefit_01(self):
        is_fbd, is_pbd = classify_dual_benefit_level("01")
        assert is_fbd is False
        assert is_pbd is True

    def test_partial_benefit_03(self):
        is_fbd, is_pbd = classify_dual_benefit_level("03")
        assert is_fbd is False
        assert is_pbd is True

    def test_partial_benefit_06(self):
        is_fbd, is_pbd = classify_dual_benefit_level("06")
        assert is_fbd is False
        assert is_pbd is True

    def test_non_dual(self):
        is_fbd, is_pbd = classify_dual_benefit_level("00")
        assert is_fbd is False
        assert is_pbd is False


class TestNewEnrollee:
    """Tests for new enrollee detection."""

    def test_2_months_ago(self):
        assert is_new_enrollee("2024-11-08", "2025-01-08") is True

    def test_3_months_ago(self):
        assert is_new_enrollee("2024-10-08", "2025-01-08") is True

    def test_4_months_ago(self):
        assert is_new_enrollee("2024-09-08", "2025-01-08") is False

    def test_1_year_ago(self):
        assert is_new_enrollee("2024-01-08", "2025-01-08") is False

    def test_no_date(self):
        assert is_new_enrollee(None) is False


# =============================================================================
# Enrollment Extraction Tests
# =============================================================================

class TestEnrollmentExtraction:
    """Tests for 834 enrollment extraction."""

    def test_extract_sample_834(self):
        """Extract from sample 834 file."""
        if not SAMPLE_834_PATH.exists():
            pytest.skip("Sample 834 file not found")

        with open(SAMPLE_834_PATH, 'r') as f:
            content = f.read()

        enrollments = parse_x12_834_enrollment(content)
        assert len(enrollments) == 5

        # Member 1: Maria Garcia - QMB Plus
        member1 = enrollments[0]
        assert member1.member_id == "MBR001"
        assert member1.mbi == "1A23BC456D7"
        assert member1.medicaid_id == "MC123456789"
        assert member1.dob == "1955-03-15"
        assert member1.age >= 69
        assert member1.sex == "F"
        assert member1.has_medicare is True
        assert member1.has_medicaid is True
        assert member1.dual_elgbl_cd == "02"
        assert member1.is_full_benefit_dual is True
        assert member1.is_partial_benefit_dual is False
        assert member1.medicare_status_code == "QMBPLUS"
        assert member1.snp is True
        assert member1.maintenance_type == "021"

        # Member 2: Robert Johnson - QMB Only
        member2 = enrollments[1]
        assert member2.member_id == "MBR002"
        assert member2.dual_elgbl_cd == "01"
        assert member2.is_partial_benefit_dual is True
        assert member2.medi_cal_aid_code == "4M"

        # Member 3: Carmen Rodriguez - SLMB Plus, Losing Medicaid
        member3 = enrollments[2]
        assert member3.dual_elgbl_cd == "04"
        assert member3.is_full_benefit_dual is True
        assert member3.coverage_end_date == "2025-02-28"
        assert member3.maintenance_type == "024"

        # Member 4: Thanh Nguyen - Medi-Cal Only
        member4 = enrollments[3]
        assert member4.mbi is None
        assert member4.has_medicare is False
        assert member4.has_medicaid is True
        assert member4.dual_elgbl_cd == "00"

        # Member 5: John Smith - Medicare Only, New Enrollee
        member5 = enrollments[4]
        assert member5.medicaid_id is None
        assert member5.has_medicare is True
        assert member5.has_medicaid is False
        assert member5.dual_elgbl_cd == "00"
        assert member5.new_enrollee is True


class TestMedicaidLossDetection:
    """Tests for Medicaid loss detection."""

    def test_losing_within_90_days(self):
        future_date = date.today() + timedelta(days=61)
        enrollment = EnrollmentRecord(
            member_id="TEST001",
            has_medicaid=True,
            coverage_end_date=future_date.strftime("%Y-%m-%d")
        )

        assert check_medicaid_loss(enrollment, 90) is True
        assert check_medicaid_loss(enrollment, 60) is False

    def test_no_end_date(self):
        enrollment = EnrollmentRecord(
            member_id="TEST002",
            has_medicaid=True,
            coverage_end_date=None
        )
        assert check_medicaid_loss(enrollment, 90) is False

    def test_termination_code(self):
        enrollment = EnrollmentRecord(
            member_id="TEST001",
            maintenance_type="024"
        )
        assert is_medicaid_terminated(enrollment) is True

    def test_not_termination(self):
        enrollment = EnrollmentRecord(
            member_id="TEST002",
            maintenance_type="021"
        )
        assert is_medicaid_terminated(enrollment) is False


class TestMedicaidStatusSummary:
    """Tests for Medicaid status summary generation."""

    def test_summary_generation(self):
        enrollment = EnrollmentRecord(
            member_id="TEST001",
            has_medicaid=True,
            has_medicare=True,
            dual_elgbl_cd="02",
            is_full_benefit_dual=True,
            coverage_end_date="2025-03-01",
            maintenance_type="024"
        )

        summary = get_medicaid_status_summary(enrollment)

        assert summary['member_id'] == "TEST001"
        assert summary['has_medicaid'] is True
        assert summary['has_medicare'] is True
        assert summary['dual_status'] == "02"
        assert summary['is_full_benefit_dual'] is True
        assert summary['coverage_end_date'] == "2025-03-01"
        assert summary['is_termination'] is True
        assert 'losing_medicaid_30d' in summary
        assert 'losing_medicaid_60d' in summary
        assert 'losing_medicaid_90d' in summary


class TestDemographicsConversion:
    """Tests for conversion to Demographics model."""

    def test_conversion(self):
        enrollment = EnrollmentRecord(
            member_id="TEST001",
            age=72,
            sex="F",
            dual_elgbl_cd="02",
            orec="0",
            crec="0",
            new_enrollee=False,
            snp=True,
            low_income=True,
            lti=False
        )

        demographics = convert_enrollment_to_demographics(enrollment)

        assert demographics.age == 72
        assert demographics.sex == "F"
        assert demographics.dual_elgbl_cd == "02"
        assert demographics.orec == "0"
        assert demographics.crec == "0"
        assert demographics.new_enrollee is False
        assert demographics.snp is True
        assert demographics.low_income is True
        assert demographics.lti is False


class TestErrorHandling:
    """Tests for error handling."""

    def test_empty_content(self):
        with pytest.raises(ValueError, match="cannot be empty"):
            parse_x12_834_enrollment("")

    def test_invalid_format(self):
        with pytest.raises(ValueError, match="Invalid or unsupported 834"):
            parse_x12_834_enrollment("INVALID*DATA*HERE~")


class TestDualStatusPriority:
    """Tests for dual status determination priority logic."""

    def test_explicit_dual_code_priority(self):
        member = X12MemberContext(
            dual_elgbl_cd="02",
            medi_cal_aid_code="4M",
            medicare_status_code="QMB"
        )
        assert determine_dual_status(member) == "02"

    def test_aid_code_priority(self):
        member = X12MemberContext(
            medi_cal_aid_code="4M",
            medicare_status_code="QMBPLUS"
        )
        assert determine_dual_status(member) == "01"

    def test_medicare_status_priority(self):
        member = X12MemberContext(
            medicare_status_code="QMBPLUS"
        )
        assert determine_dual_status(member) == "02"

    def test_both_coverages_default(self):
        member = X12MemberContext(
            has_medicare=True,
            has_medicaid=True
        )
        assert determine_dual_status(member) == "08"

    def test_non_dual_default(self):
        member = X12MemberContext()
        assert determine_dual_status(member) == "00"


# =============================================================================
# CA DHCS PACE Sample Tests
# =============================================================================

class TestCaDhcsPaceSamples:
    """Tests for CA DHCS PACE enrollment samples."""

    def test_sample_834_02_basic_fields(self):
        if not SAMPLE_834_02_PATH.exists():
            pytest.skip("Sample 834_02 file not found")

        with open(SAMPLE_834_02_PATH, 'r') as f:
            content = f.read()

        enrollments = parse_x12_834_enrollment(content)
        assert len(enrollments) == 1

        member = enrollments[0]
        assert member.source == "DHCS834-DA"
        assert member.report_date == "2025-01-24"
        assert member.member_id == "randomParticipantID"
        assert member.sex == "F"
        assert member.city == "LOS ANGELES"
        assert member.state == "CA"
        assert member.fame_county_id == "19"
        assert member.medi_cal_aid_code == "10"
        assert member.maintenance_type == "001"
        assert member.language == "Spanish"

    def test_sample_834_03_south_la_pace(self):
        if not SAMPLE_834_03_PATH.exists():
            pytest.skip("Sample 834_03 file not found")

        with open(SAMPLE_834_03_PATH, 'r') as f:
            content = f.read()

        enrollments = parse_x12_834_enrollment(content)
        assert len(enrollments) == 1

        member = enrollments[0]
        assert member.source == "SLA-DHCS834-DA"
        assert member.fame_county_id == "19"
        assert member.medi_cal_aid_code == "60"
        assert member.hcp_code == "957"

    def test_sample_834_04_with_race(self):
        if not SAMPLE_834_04_PATH.exists():
            pytest.skip("Sample 834_04 file not found")

        with open(SAMPLE_834_04_PATH, 'r') as f:
            content = f.read()

        enrollments = parse_x12_834_enrollment(content)
        assert len(enrollments) == 1

        member = enrollments[0]
        assert member.race == "Black or African American"
        assert member.fame_redetermination_date == "2026-05-01"
        assert member.medi_cal_aid_code == "16"

    def test_sample_834_05_with_amount(self):
        if not SAMPLE_834_05_PATH.exists():
            pytest.skip("Sample 834_05 file not found")

        with open(SAMPLE_834_05_PATH, 'r') as f:
            content = f.read()

        enrollments = parse_x12_834_enrollment(content)
        assert len(enrollments) == 1

        member = enrollments[0]
        assert member.amount_qualifier == "R"
        assert member.amount == 1237.0
        assert member.race == "Hispanic or Latino"
        assert member.hcp_status == "P4"

    def test_sample_834_06_multi_member(self):
        if not SAMPLE_834_06_PATH.exists():
            pytest.skip("Sample 834_06 file not found")

        with open(SAMPLE_834_06_PATH, 'r') as f:
            content = f.read()

        enrollments = parse_x12_834_enrollment(content)
        assert len(enrollments) == 2

        member1 = enrollments[0]
        assert member1.first_name == "randomFName1"
        assert member1.race == "Black or African American"

        member2 = enrollments[1]
        assert member2.first_name == "randomFName2"
        assert member2.race == "Hispanic or Latino"

    def test_all_samples_parse(self):
        sample_paths = [
            SAMPLE_834_02_PATH,
            SAMPLE_834_03_PATH,
            SAMPLE_834_04_PATH,
            SAMPLE_834_05_PATH,
            SAMPLE_834_06_PATH,
        ]

        for path in sample_paths:
            if not path.exists():
                pytest.skip(f"Sample file {path.name} not found")

            with open(path, 'r') as f:
                content = f.read()

            enrollments = parse_x12_834_enrollment(content)
            assert len(enrollments) >= 1

            for e in enrollments:
                assert e.member_id is not None
                assert e.source is not None

    def test_hcp_history_parsing(self):
        if not SAMPLE_834_06_PATH.exists():
            pytest.skip("Sample 834_06 file not found")

        with open(SAMPLE_834_06_PATH, 'r') as f:
            content = f.read()

        enrollments = parse_x12_834_enrollment(content)
        member1 = enrollments[0]

        assert member1.hcp_history is not None
        assert len(member1.hcp_history) >= 1

        hcp = member1.hcp_history[0]
        assert hcp.start_date is not None
        assert hcp.end_date is not None
        assert hcp.hcp_code is not None
