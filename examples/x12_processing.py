"""
X12 Claims Processing Examples
==============================

Demonstrates processing X12 837 claims and 834 enrollment files.
"""

from cms_hcc import (
    RiskCalculator,
    Beneficiary,
    extract_services,
    parse_x12_834,
    convert_enrollment_to_beneficiary,
    check_medicaid_loss,
    get_medicaid_status,
    load_x12_837_sample,
    load_x12_834_sample,
)


def example_x12_837_processing():
    """Process X12 837 claims."""
    print("=" * 60)
    print("Example 1: X12 837 Claims Processing")
    print("=" * 60)

    # Load sample 837 claim
    claim_data = load_x12_837_sample(0)
    print(f"\nLoaded 837 sample ({len(claim_data)} bytes)")

    # Extract service-level data
    services = extract_services(claim_data, format="837")
    print(f"Extracted {len(services)} service records")

    # Show service details
    for i, svc in enumerate(services[:3]):  # Show first 3
        print(f"\n  Service {i+1}:")
        print(f"    Claim ID: {svc.claim_id}")
        print(f"    Procedure: {svc.procedure_code}")
        print(f"    Date: {svc.date_of_service}")
        print(f"    Diagnoses: {svc.claim_diagnoses}")

    # Calculate risk score
    calculator = RiskCalculator(apply_claim_filter=True)
    beneficiary = Beneficiary(age=72, sex="M", dual_status="02")

    result = calculator.calculate_from_services(services, beneficiary)
    print(f"\nRisk Score: {result.risk_score:.4f}")
    print(f"HCC Codes: {result.hcc_codes}")
    print(f"Eligible Services: {len(result.service_records)}")


def example_x12_834_enrollment():
    """Process X12 834 enrollment for dual eligibility."""
    print("\n" + "=" * 60)
    print("Example 2: X12 834 Enrollment Processing")
    print("=" * 60)

    # Load sample 834 enrollment
    enrollment_data = load_x12_834_sample(1)
    print(f"\nLoaded 834 sample ({len(enrollment_data)} bytes)")

    # Parse enrollment records
    enrollments = parse_x12_834(enrollment_data)
    print(f"Parsed {len(enrollments)} enrollment records")

    for enrollment in enrollments:
        print(f"\n  Member: {enrollment.member_id}")
        print(f"    Name: {enrollment.first_name} {enrollment.last_name}")
        print(f"    DOB: {enrollment.dob}")
        print(f"    MBI: {enrollment.mbi}")
        print(f"    Has Medicare: {enrollment.has_medicare}")
        print(f"    Has Medicaid: {enrollment.has_medicaid}")
        print(f"    Dual Status: {enrollment.dual_elgbl_cd}")
        print(f"    Full Benefit Dual: {enrollment.is_full_benefit_dual}")
        print(f"    Partial Benefit Dual: {enrollment.is_partial_benefit_dual}")

        # Convert to beneficiary for risk calculation
        beneficiary = convert_enrollment_to_beneficiary(enrollment)
        print(f"\n    Converted to Beneficiary:")
        print(f"      Age: {beneficiary.age}")
        print(f"      Sex: {beneficiary.sex}")
        print(f"      Dual Status: {beneficiary.dual_status}")


def example_medicaid_monitoring():
    """Monitor Medicaid coverage status."""
    print("\n" + "=" * 60)
    print("Example 3: Medicaid Coverage Monitoring")
    print("=" * 60)

    enrollment_data = load_x12_834_sample(1)
    enrollments = parse_x12_834(enrollment_data)

    for enrollment in enrollments:
        print(f"\nMember: {enrollment.member_id}")

        # Get comprehensive status
        status = get_medicaid_status(enrollment)

        print(f"  Has Medicaid: {status['has_medicaid']}")
        print(f"  Has Medicare: {status['has_medicare']}")
        print(f"  Dual Status: {status['dual_status']}")
        print(f"  Coverage End: {status['coverage_end_date']}")
        print(f"  Is Termination: {status['is_termination']}")

        # Check for impending Medicaid loss
        if check_medicaid_loss(enrollment, within_days=90):
            print(f"  ⚠️  ALERT: Losing Medicaid coverage within 90 days!")
            print(f"     Expected RAF impact: -30% to -50%")


def example_combined_workflow():
    """Combined 834 + 837 workflow."""
    print("\n" + "=" * 60)
    print("Example 4: Combined Enrollment + Claims Workflow")
    print("=" * 60)

    # Step 1: Get demographics from 834 enrollment
    enrollment_data = load_x12_834_sample(1)
    enrollments = parse_x12_834(enrollment_data)

    if not enrollments:
        print("No enrollment records found")
        return

    enrollment = enrollments[0]
    beneficiary = convert_enrollment_to_beneficiary(enrollment)
    print(f"\nStep 1: Loaded enrollment for {enrollment.first_name} {enrollment.last_name}")
    print(f"  Dual Status: {enrollment.dual_elgbl_cd}")

    # Step 2: Process claims from 837
    claim_data = load_x12_837_sample(0)
    services = extract_services(claim_data, format="837")
    print(f"\nStep 2: Extracted {len(services)} services from claims")

    # Step 3: Calculate risk score with accurate dual status
    calculator = RiskCalculator(apply_claim_filter=True)
    result = calculator.calculate_from_services(services, beneficiary)

    print(f"\nStep 3: Risk Calculation Results")
    print(f"  Risk Score: {result.risk_score:.4f}")
    print(f"  HCC Codes: {result.hcc_codes}")
    print(f"  Payment RAF: {result.payment_score:.4f}")


def main():
    """Run all examples."""
    example_x12_837_processing()
    example_x12_834_enrollment()
    example_medicaid_monitoring()
    example_combined_workflow()

    print("\n" + "=" * 60)
    print("X12 Processing Examples Completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
