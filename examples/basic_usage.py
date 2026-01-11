"""
Basic Usage Examples
====================

Demonstrates the core functionality of the CMS-HCC library.
"""

from cms_hcc import RiskCalculator, Beneficiary


def example_simple_calculation():
    """Simple risk score calculation from diagnosis codes."""
    print("=" * 60)
    print("Example 1: Simple Risk Score Calculation")
    print("=" * 60)

    # Initialize calculator with default settings (V28 model)
    calculator = RiskCalculator()

    # Define beneficiary demographics
    beneficiary = Beneficiary(age=67, sex="F")

    # Calculate risk score from diagnosis codes
    diagnosis_codes = ["E11.9", "I10", "N18.3"]  # Diabetes, HTN, CKD Stage 3
    result = calculator.calculate(diagnosis_codes, beneficiary)

    print(f"\nDiagnosis Codes: {diagnosis_codes}")
    print(f"Beneficiary: Age {beneficiary.age}, Sex {beneficiary.sex}")
    print(f"\nRisk Score: {result.risk_score:.4f}")
    print(f"HCC Codes: {result.hcc_codes}")
    print(f"Payment RAF: {result.payment_score:.4f}")

    # Show HCC details
    print("\nHCC Details:")
    for hcc in result.hcc_details:
        print(f"  HCC {hcc.code}: {hcc.description} (coef: {hcc.coefficient:.4f})")


def example_dual_eligible():
    """Risk calculation for dual-eligible beneficiary."""
    print("\n" + "=" * 60)
    print("Example 2: Dual-Eligible Beneficiary")
    print("=" * 60)

    calculator = RiskCalculator()

    # Full Benefit Dual (QMB Plus) - gets higher coefficients
    beneficiary = Beneficiary(
        age=72,
        sex="M",
        dual_status="02",  # Full Benefit Dual
    )

    diagnosis_codes = ["E11.9", "I50.22"]  # Diabetes, CHF
    result = calculator.calculate(diagnosis_codes, beneficiary)

    print(f"\nDual Status: Full Benefit Dual (02)")
    print(f"Risk Score: {result.risk_score:.4f}")
    print(f"HCC Codes: {result.hcc_codes}")

    # Compare with non-dual
    non_dual_beneficiary = Beneficiary(age=72, sex="M", dual_status="00")
    non_dual_result = calculator.calculate(diagnosis_codes, non_dual_beneficiary)

    print(f"\nNon-Dual Risk Score: {non_dual_result.risk_score:.4f}")
    print(f"Dual Benefit Impact: +{(result.risk_score - non_dual_result.risk_score) / non_dual_result.risk_score * 100:.1f}%")


def example_payment_adjustments():
    """Apply payment adjustments (MACI, normalization)."""
    print("\n" + "=" * 60)
    print("Example 3: Payment RAF Adjustments")
    print("=" * 60)

    calculator = RiskCalculator()
    beneficiary = Beneficiary(age=70, sex="F")
    diagnosis_codes = ["E11.9", "I50.22", "N18.3"]

    # Calculate with 2026 payment adjustments
    result = calculator.calculate(
        diagnosis_codes,
        beneficiary,
        coding_intensity_adjustment=0.059,  # MACI 5.9%
        normalization_factor=1.015,          # 2026 normalization
        frailty_adjustment=0.0,
    )

    print(f"\nBase Risk Score: {result.risk_score:.4f}")
    print(f"Payment Risk Score: {result.payment_score:.4f}")
    print(f"\nAdjustments Applied:")
    print(f"  - MACI: 5.9% reduction")
    print(f"  - Normalization: 1.015 factor")


def example_multiple_models():
    """Compare results across different HCC models."""
    print("\n" + "=" * 60)
    print("Example 4: Model Comparison")
    print("=" * 60)

    beneficiary = Beneficiary(age=68, sex="M")
    diagnosis_codes = ["E11.9", "I10", "J44.9"]  # Diabetes, HTN, COPD

    models = [
        "CMS-HCC Model V22",
        "CMS-HCC Model V24",
        "CMS-HCC Model V28",
    ]

    print(f"\nDiagnosis Codes: {diagnosis_codes}")
    print()

    for model in models:
        calculator = RiskCalculator(model=model)
        result = calculator.calculate(diagnosis_codes, beneficiary)
        print(f"{model}:")
        print(f"  Risk Score: {result.risk_score:.4f}")
        print(f"  HCC Codes: {result.hcc_codes}")


def example_esrd_patient():
    """ESRD patient with coefficient prefix override."""
    print("\n" + "=" * 60)
    print("Example 5: ESRD Patient with Prefix Override")
    print("=" * 60)

    # ESRD patient with incorrect OREC in source data
    calculator = RiskCalculator(model="CMS-HCC ESRD Model V24")

    beneficiary = Beneficiary(
        age=65,
        sex="F",
        original_entitlement="0",  # Should be '2' but data is wrong
    )

    diagnosis_codes = ["N18.6", "E11.22", "I12.0"]

    # Without override
    result_no_override = calculator.calculate(diagnosis_codes, beneficiary)

    # With ESRD dialysis prefix override
    result_with_override = calculator.calculate(
        diagnosis_codes,
        beneficiary,
        coefficient_prefix="DI_",  # Force ESRD Dialysis coefficients
    )

    print(f"\nWithout Prefix Override: {result_no_override.risk_score:.4f}")
    print(f"With DI_ Prefix Override: {result_with_override.risk_score:.4f}")
    print(f"\nUse prefix_override when demographic data is incorrect")


def main():
    """Run all examples."""
    example_simple_calculation()
    example_dual_eligible()
    example_payment_adjustments()
    example_multiple_models()
    example_esrd_patient()

    print("\n" + "=" * 60)
    print("Examples completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
