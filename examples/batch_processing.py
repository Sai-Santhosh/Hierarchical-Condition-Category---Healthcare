"""
Batch Processing Examples
=========================

Demonstrates batch processing and Databricks/PySpark integration.
"""

import json
from typing import List, Dict

from cms_hcc import RiskCalculator, Beneficiary


def example_batch_calculation():
    """Process multiple beneficiaries in a batch."""
    print("=" * 60)
    print("Example 1: Batch Processing")
    print("=" * 60)

    # Sample beneficiary data
    beneficiaries = [
        {
            "id": "001",
            "age": 67,
            "sex": "F",
            "dual_status": "00",
            "diagnoses": ["E11.9", "I10"],
        },
        {
            "id": "002",
            "age": 45,
            "sex": "M",
            "dual_status": "02",
            "diagnoses": ["N18.4", "F32.9"],
        },
        {
            "id": "003",
            "age": 78,
            "sex": "F",
            "dual_status": "01",
            "diagnoses": ["F03.90", "I48.91", "E11.9"],
        },
        {
            "id": "004",
            "age": 82,
            "sex": "M",
            "dual_status": "00",
            "diagnoses": ["J44.9", "I50.22"],
        },
    ]

    calculator = RiskCalculator()
    results = []

    print(f"\nProcessing {len(beneficiaries)} beneficiaries...")

    for ben_data in beneficiaries:
        beneficiary = Beneficiary(
            age=ben_data["age"],
            sex=ben_data["sex"],
            dual_status=ben_data["dual_status"],
        )

        result = calculator.calculate(ben_data["diagnoses"], beneficiary)

        results.append({
            "beneficiary_id": ben_data["id"],
            "age": ben_data["age"],
            "sex": ben_data["sex"],
            "dual_status": ben_data["dual_status"],
            "diagnosis_count": len(ben_data["diagnoses"]),
            "risk_score": round(result.risk_score, 4),
            "payment_score": round(result.payment_score, 4),
            "hcc_count": len(result.hcc_codes),
            "hcc_codes": result.hcc_codes,
        })

    # Print results table
    print(f"\n{'ID':<8} {'Age':<5} {'Sex':<5} {'Dual':<6} {'RAF':<8} {'HCCs':<20}")
    print("-" * 60)
    for r in results:
        print(
            f"{r['beneficiary_id']:<8} "
            f"{r['age']:<5} "
            f"{r['sex']:<5} "
            f"{r['dual_status']:<6} "
            f"{r['risk_score']:<8.4f} "
            f"{', '.join(r['hcc_codes']) if r['hcc_codes'] else 'None':<20}"
        )

    # Export to JSON
    output_file = "batch_results.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults exported to {output_file}")


def example_risk_stratification():
    """Stratify members by risk level."""
    print("\n" + "=" * 60)
    print("Example 2: Risk Stratification")
    print("=" * 60)

    # Simulate a larger population
    import random
    random.seed(42)

    diagnosis_pool = [
        ["E11.9"],  # Diabetes
        ["I10"],  # Hypertension
        ["E11.9", "I10"],  # Diabetes + HTN
        ["E11.9", "I10", "N18.3"],  # Diabetes + HTN + CKD
        ["I50.22", "E11.9"],  # CHF + Diabetes
        ["F32.9"],  # Depression
        ["J44.9", "I10"],  # COPD + HTN
        ["N18.4", "E11.9", "I50.22"],  # CKD + Diabetes + CHF
    ]

    calculator = RiskCalculator()
    scores = []

    print("\nSimulating 100 beneficiaries...")

    for i in range(100):
        age = random.randint(55, 90)
        sex = random.choice(["M", "F"])
        dual = random.choice(["00", "00", "00", "02", "01"])  # Most non-dual
        diagnoses = random.choice(diagnosis_pool)

        beneficiary = Beneficiary(age=age, sex=sex, dual_status=dual)
        result = calculator.calculate(diagnoses, beneficiary)
        scores.append(result.risk_score)

    # Stratify
    low_risk = sum(1 for s in scores if s < 0.5)
    medium_risk = sum(1 for s in scores if 0.5 <= s < 1.0)
    high_risk = sum(1 for s in scores if 1.0 <= s < 1.5)
    very_high_risk = sum(1 for s in scores if s >= 1.5)

    print(f"\nRisk Stratification:")
    print(f"  Low Risk (< 0.5):        {low_risk:3d} ({low_risk}%)")
    print(f"  Medium Risk (0.5-1.0):   {medium_risk:3d} ({medium_risk}%)")
    print(f"  High Risk (1.0-1.5):     {high_risk:3d} ({high_risk}%)")
    print(f"  Very High Risk (>= 1.5): {very_high_risk:3d} ({very_high_risk}%)")
    print(f"\n  Average RAF: {sum(scores) / len(scores):.3f}")
    print(f"  Min RAF: {min(scores):.3f}")
    print(f"  Max RAF: {max(scores):.3f}")


def example_pyspark_udf_template():
    """Template for PySpark pandas_udf integration."""
    print("\n" + "=" * 60)
    print("Example 3: PySpark UDF Template")
    print("=" * 60)

    template = '''
# PySpark pandas_udf Template for CMS-HCC
# ========================================
# 
# This template shows how to integrate cms-hcc with Databricks/PySpark
# for processing millions of beneficiaries.

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.functions import pandas_udf
from pyspark.sql.types import StructType, StructField, FloatType, ArrayType, StringType
import pandas as pd

from cms_hcc import RiskCalculator, Beneficiary

# Define output schema
hcc_result_schema = StructType([
    StructField("risk_score", FloatType(), True),
    StructField("demographic_score", FloatType(), True),
    StructField("condition_score", FloatType(), True),
    StructField("payment_score", FloatType(), True),
    StructField("hcc_codes", ArrayType(StringType()), True),
])

# Initialize calculator (serialized to executors)
calculator = RiskCalculator(model="CMS-HCC Model V28")

@pandas_udf(hcc_result_schema)
def calculate_hcc_udf(
    age_series: pd.Series,
    sex_series: pd.Series,
    dual_series: pd.Series,
    diagnosis_series: pd.Series,
) -> pd.DataFrame:
    """Calculate HCC risk scores for a batch of beneficiaries."""
    results = []

    for age, sex, dual, diagnoses in zip(
        age_series, sex_series, dual_series, diagnosis_series
    ):
        try:
            beneficiary = Beneficiary(
                age=int(age),
                sex=sex,
                dual_status=dual if dual else "NA",
            )

            result = calculator.calculate(diagnoses, beneficiary)

            results.append({
                "risk_score": float(result.risk_score),
                "demographic_score": float(result.demographic_score),
                "condition_score": float(result.condition_score),
                "payment_score": float(result.payment_score),
                "hcc_codes": result.hcc_codes,
            })

        except Exception as e:
            # Log error, return nulls
            print(f"Error: {e}")
            results.append({
                "risk_score": None,
                "demographic_score": None,
                "condition_score": None,
                "payment_score": None,
                "hcc_codes": None,
            })

    return pd.DataFrame(results)


# Usage in Databricks:
# --------------------
# df = df.withColumn(
#     "hcc_result",
#     calculate_hcc_udf(
#         F.col("age"),
#         F.col("sex"),
#         F.col("dual_status"),
#         F.col("diagnosis_codes"),  # Array column
#     )
# )
# 
# # Expand struct to columns
# df = df.select(
#     "*",
#     F.col("hcc_result.risk_score").alias("risk_score"),
#     F.col("hcc_result.hcc_codes").alias("hcc_codes"),
# ).drop("hcc_result")

# Performance Tips:
# -----------------
# - Repartition data to balance workload
# - Use broadcast variables for reference data
# - Cache intermediate DataFrames
# - Process in batches of 100K-500K rows
'''

    print(template)
    print("\n(Template saved to examples/pyspark_udf_template.py)")


def main():
    """Run all examples."""
    example_batch_calculation()
    example_risk_stratification()
    example_pyspark_udf_template()

    print("\n" + "=" * 60)
    print("Batch Processing Examples Completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
