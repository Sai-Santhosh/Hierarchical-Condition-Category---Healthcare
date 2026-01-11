"""
Command-Line Interface
======================

Provides command-line access to CMS-HCC risk score calculations.

Usage:
    cms-hcc calculate --age 67 --sex F --diagnoses E11.9,I10,N18.3
    cms-hcc models
    cms-hcc version
"""

import argparse
import json
import sys
from typing import List, Optional


def parse_diagnoses(diagnosis_str: str) -> List[str]:
    """Parse comma-separated diagnosis codes."""
    if not diagnosis_str:
        return []
    return [dx.strip() for dx in diagnosis_str.split(",") if dx.strip()]


def cmd_calculate(args: argparse.Namespace) -> int:
    """Execute calculate command."""
    from cms_hcc import RiskCalculator, Beneficiary

    # Parse diagnosis codes
    diagnosis_codes = parse_diagnoses(args.diagnoses)

    # Build beneficiary
    beneficiary = Beneficiary(
        age=args.age,
        sex=args.sex,
        dual_status=args.dual_status or "NA",
        original_entitlement=args.orec or "0",
        current_entitlement=args.crec or "0",
        is_new_enrollee=args.new_enrollee,
        is_institutionalized=args.institutionalized,
    )

    # Calculate
    calculator = RiskCalculator(
        model=args.model,
        apply_claim_filter=False,  # Direct diagnosis input
    )

    result = calculator.calculate(
        diagnosis_codes=diagnosis_codes,
        beneficiary=beneficiary,
        coding_intensity_adjustment=args.maci,
        normalization_factor=args.norm_factor,
    )

    # Output
    if args.json:
        output = {
            "risk_score": round(result.risk_score, 4),
            "demographic_score": round(result.demographic_score, 4),
            "condition_score": round(result.condition_score, 4),
            "payment_score": round(result.payment_score, 4),
            "hcc_codes": result.hcc_codes,
            "model": result.model,
            "input_diagnoses": diagnosis_codes,
        }
        print(json.dumps(output, indent=2))
    else:
        print(f"\n{'='*50}")
        print(f"CMS-HCC Risk Score Calculation")
        print(f"{'='*50}")
        print(f"Model: {result.model}")
        print(f"Input Diagnoses: {', '.join(diagnosis_codes) if diagnosis_codes else 'None'}")
        print(f"\nBeneficiary:")
        print(f"  Age: {args.age}")
        print(f"  Sex: {args.sex}")
        print(f"  Dual Status: {args.dual_status or 'NA'}")
        print(f"\nResults:")
        print(f"  Risk Score: {result.risk_score:.4f}")
        print(f"  Demographic Score: {result.demographic_score:.4f}")
        print(f"  Condition Score: {result.condition_score:.4f}")
        print(f"  Payment Score: {result.payment_score:.4f}")
        print(f"\nActive HCCs: {', '.join(result.hcc_codes) if result.hcc_codes else 'None'}")
        
        if result.hcc_details:
            print(f"\nHCC Details:")
            for hcc in result.hcc_details:
                coef = f"{hcc.coefficient:.4f}" if hcc.coefficient else "N/A"
                print(f"  {hcc.code}: {hcc.description or 'No description'} ({coef})")
        print()

    return 0


def cmd_models(args: argparse.Namespace) -> int:
    """List available models."""
    models = [
        ("CMS-HCC Model V22", "2024-2025", "Legacy community model"),
        ("CMS-HCC Model V24", "2024-2026", "Current community model"),
        ("CMS-HCC Model V28", "2025-2026", "Latest community model"),
        ("CMS-HCC ESRD Model V21", "2024-2025", "End-Stage Renal Disease"),
        ("CMS-HCC ESRD Model V24", "2025-2026", "ESRD (current)"),
        ("RxHCC Model V08", "2024-2026", "Part D prescription drug"),
    ]

    print("\nSupported HCC Models:")
    print("-" * 70)
    for name, years, desc in models:
        print(f"  {name:<30} {years:<12} {desc}")
    print()

    return 0


def cmd_version(args: argparse.Namespace) -> int:
    """Show version information."""
    from cms_hcc import __version__
    print(f"cms-hcc version {__version__}")
    return 0


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser."""
    parser = argparse.ArgumentParser(
        prog="cms-hcc",
        description="CMS-HCC Risk Adjustment Calculator",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Calculate command
    calc_parser = subparsers.add_parser(
        "calculate",
        help="Calculate HCC risk score",
        aliases=["calc"],
    )
    calc_parser.add_argument(
        "--age", "-a",
        type=int,
        required=True,
        help="Beneficiary age",
    )
    calc_parser.add_argument(
        "--sex", "-s",
        choices=["M", "F"],
        required=True,
        help="Beneficiary sex (M or F)",
    )
    calc_parser.add_argument(
        "--diagnoses", "-d",
        type=str,
        default="",
        help="Comma-separated ICD-10 diagnosis codes",
    )
    calc_parser.add_argument(
        "--model", "-m",
        type=str,
        default="CMS-HCC Model V28",
        help="HCC model (default: CMS-HCC Model V28)",
    )
    calc_parser.add_argument(
        "--dual-status",
        type=str,
        help="Dual eligibility code (00-08)",
    )
    calc_parser.add_argument(
        "--orec",
        type=str,
        help="Original reason for entitlement (0-3)",
    )
    calc_parser.add_argument(
        "--crec",
        type=str,
        help="Current reason for entitlement (0-3)",
    )
    calc_parser.add_argument(
        "--new-enrollee",
        action="store_true",
        help="Beneficiary is a new enrollee",
    )
    calc_parser.add_argument(
        "--institutionalized",
        action="store_true",
        help="Beneficiary is long-term institutionalized",
    )
    calc_parser.add_argument(
        "--maci",
        type=float,
        default=0.0,
        help="Coding intensity adjustment (0.0-1.0)",
    )
    calc_parser.add_argument(
        "--norm-factor",
        type=float,
        default=1.0,
        help="Normalization factor",
    )
    calc_parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )
    calc_parser.set_defaults(func=cmd_calculate)

    # Models command
    models_parser = subparsers.add_parser(
        "models",
        help="List available HCC models",
    )
    models_parser.set_defaults(func=cmd_models)

    # Version command
    version_parser = subparsers.add_parser(
        "version",
        help="Show version information",
    )
    version_parser.set_defaults(func=cmd_version)

    return parser


def main() -> int:
    """Main entry point for CLI."""
    parser = create_parser()
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return 0

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
