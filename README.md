# CMS-HCC Risk Adjustment Library

<p align="center">
  <img src="https://img.shields.io/badge/python-3.9+-blue.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/license-MIT-green.svg" alt="MIT License">
  <img src="https://img.shields.io/badge/pydantic-v2-orange.svg" alt="Pydantic v2">
  <img src="https://img.shields.io/badge/status-production--ready-brightgreen.svg" alt="Production Ready">
</p>

<p align="center">
  <strong>A production-grade Python library for calculating CMS Hierarchical Condition Category (HCC) risk adjustment scores from healthcare claims and enrollment data.</strong>
</p>

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🏥 **Multiple HCC Models** | Full support for CMS-HCC V22, V24, V28, ESRD V21/V24, and RxHCC V08 |
| 📄 **Multi-Format Input** | Process FHIR ExplanationOfBenefit, X12 837 Claims, X12 834 Enrollment |
| 👥 **Dual Eligibility** | Accurate Medicare-Medicaid dual status detection from enrollment files |
| 🔍 **CMS Filtering** | Built-in eligible CPT/HCPCS and Type of Bill filtering rules |
| 💰 **Payment Adjustments** | MACI, normalization factors, and frailty score support |
| ⚡ **Databricks Ready** | Optimized for large-scale batch processing with pandas_udf |
| 🔒 **Type-Safe** | Full Pydantic v2 validation throughout |

---

## 📦 Installation

```bash
pip install cms-hcc
```

**With PySpark/Databricks support:**
```bash
pip install cms-hcc[spark]
```

**Development installation:**
```bash
git clone https://github.com/saisanthoshvc/cms-hcc.git
cd cms-hcc
pip install -e ".[dev]"
```

---

## 🚀 Quick Start

### Basic Risk Score Calculation

```python
from cms_hcc import RiskCalculator, Demographics

# Initialize calculator with default V28 model
calculator = RiskCalculator()

# Define beneficiary demographics
demographics = Demographics(age=67, sex="F")

# Calculate risk score from diagnosis codes
diagnosis_codes = ["E11.9", "I10", "N18.3"]  # Diabetes, HTN, CKD Stage 3
result = calculator.calculate_from_diagnoses(diagnosis_codes, demographics)

print(f"Risk Score: {result.risk_score:.4f}")
print(f"HCC Codes: {result.hcc_list}")
print(f"Payment RAF: {result.payment_raf:.4f}")
```

### Process FHIR ExplanationOfBenefit Resources

```python
from cms_hcc import RiskCalculator, Demographics, get_fhir_eob_sample_list

calculator = RiskCalculator(filter_claims=True)

# Load sample FHIR EOB data
eob_list = get_fhir_eob_sample_list()

demographics = Demographics(
    age=72,
    sex="M",
    dual_elgbl_cd="02",  # Full Benefit Dual
)

result = calculator.calculate_from_fhir_eobs(eob_list, demographics)
print(f"Risk Score: {result.risk_score:.4f}")
print(f"Eligible Services: {len(result.service_level_data)}")
```

### Process X12 837 Claims

```python
from cms_hcc import RiskCalculator, Demographics, extract_service_data, get_x12_837_sample

calculator = RiskCalculator(filter_claims=True)

# Load and extract service data from X12 837
x12_claim = get_x12_837_sample(0)
services = extract_service_data(x12_claim, format="837")

demographics = Demographics(age=68, sex="F")
result = calculator.calculate_from_service_lines(
    [svc.model_dump() for svc in services],
    demographics
)
```

### Process X12 834 Enrollment for Dual Status

```python
from cms_hcc import (
    parse_x12_834_enrollment,
    convert_enrollment_to_demographics,
    check_medicaid_loss,
    get_x12_834_sample
)

# Parse enrollment file
enrollment_data = get_x12_834_sample(1)
enrollments = parse_x12_834_enrollment(enrollment_data)

for enrollment in enrollments:
    print(f"Member: {enrollment.member_id}")
    print(f"  MBI: {enrollment.mbi}")
    print(f"  Dual Status: {enrollment.dual_elgbl_cd}")
    print(f"  Full Benefit Dual: {enrollment.is_full_benefit_dual}")
    
    # Convert to demographics for risk calculation
    demographics = convert_enrollment_to_demographics(enrollment)
    
    # Check for Medicaid loss within 90 days
    if check_medicaid_loss(enrollment, within_days=90):
        print("  ⚠️ Losing Medicaid coverage soon!")
```

---

## 📋 Supported Models

| Model | Version | Description |
|-------|---------|-------------|
| CMS-HCC Model V22 | 2017 | Community, Institutional, New Enrollee |
| CMS-HCC Model V24 | 2020 | Community, Institutional, New Enrollee |
| CMS-HCC Model V28 | 2024 | Latest CMS-HCC model |
| CMS-HCC ESRD Model V21 | 2019 | Dialysis, Transplant, Functioning Graft |
| CMS-HCC ESRD Model V24 | 2024 | Dialysis, Transplant, Functioning Graft |
| RxHCC Model V08 | 2024 | Prescription drug model |

---

## ⚙️ Configuration

### Calculator Options

```python
calculator = RiskCalculator(
    filter_claims=True,                              # Enable CMS filtering
    model_name="CMS-HCC Model V28",                  # Select model
    proc_filtering_filename="ra_eligible_cpt_hcpcs_2026.csv",
    dx_cc_mapping_filename="ra_dx_to_cc_2026.csv",
    hierarchies_filename="ra_hierarchies_2026.csv",
    coefficients_filename="ra_coefficients_2026.csv",
)
```

### Payment Adjustments

```python
result = calculator.calculate_from_diagnoses(
    diagnosis_codes,
    demographics,
    coding_intensity_adjustment=0.059,  # MACI (5.9%)
    normalization_factor=1.015,          # 2026 normalization
    frailty_adjustment=0.0,              # PACE/SNP frailty
)
```

### ESRD Prefix Override

```python
calculator = RiskCalculator(model_name="CMS-HCC ESRD Model V24")

result = calculator.calculate_from_diagnoses(
    diagnosis_codes,
    demographics,
    prefix_override="DI_"  # Force Dialysis coefficients
)
```

---

## 🔧 Advanced Usage

### Batch Processing with PySpark

```python
from pyspark.sql.functions import pandas_udf
from pyspark.sql.types import StructType, StructField, FloatType, ArrayType, StringType
import pandas as pd
from cms_hcc import RiskCalculator, Demographics

calculator = RiskCalculator()

@pandas_udf(StructType([
    StructField("risk_score", FloatType()),
    StructField("hcc_codes", ArrayType(StringType())),
]))
def calculate_hcc_batch(
    age: pd.Series,
    sex: pd.Series,
    dual: pd.Series,
    diagnoses: pd.Series,
) -> pd.DataFrame:
    results = []
    for a, s, d, dx in zip(age, sex, dual, diagnoses):
        demo = Demographics(age=int(a), sex=s, dual_elgbl_cd=d or "00")
        result = calculator.calculate_from_diagnoses(dx, demo)
        results.append({
            "risk_score": float(result.risk_score),
            "hcc_codes": result.hcc_list,
        })
    return pd.DataFrame(results)

# Apply to Spark DataFrame
df = df.withColumn("hcc", calculate_hcc_batch("age", "sex", "dual_status", "diagnosis_codes"))
```

---

## 📊 API Reference

### Core Classes

| Class | Description |
|-------|-------------|
| `RiskCalculator` | Main entry point for HCC calculations |
| `Demographics` | Beneficiary demographic information |
| `ServiceLineData` | Claim service line data |
| `RiskAdjustmentResult` | Calculation result with scores and details |
| `HccDetail` | Individual HCC code with coefficient |
| `EnrollmentRecord` | X12 834 enrollment data |

### Functions

| Function | Description |
|----------|-------------|
| `extract_service_data()` | Extract service data from FHIR/X12 837 |
| `extract_service_data_list()` | Batch extraction |
| `parse_x12_834_enrollment()` | Parse X12 834 enrollment |
| `apply_claim_filters()` | Apply CMS filtering rules |
| `get_fhir_eob_sample()` | Load sample FHIR EOB |
| `get_x12_837_sample()` | Load sample X12 837 |
| `get_x12_834_sample()` | Load sample X12 834 |

---

## 📁 Project Structure

```
cms-hcc/
├── src/cms_hcc/
│   ├── __init__.py           # Package exports
│   ├── calculator.py         # RiskCalculator class
│   ├── schemas.py            # Pydantic models
│   ├── constants.py          # CMS constants
│   ├── cli.py                # Command-line interface
│   ├── extractors/           # Data extraction modules
│   ├── filters/              # CMS filtering rules
│   ├── models/               # Risk calculation logic
│   ├── loaders/              # Reference data loading
│   ├── reference_data/       # CMS reference files
│   └── samples/              # Sample data files
├── tests/                    # Test suite
├── examples/                 # Usage examples
├── pyproject.toml
├── requirements.txt
├── LICENSE
└── README.md
```

---

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=cms_hcc --cov-report=html

# Run specific test
pytest tests/test_risk_calculator.py -v
```

---

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 👤 Author

**Sai Santhosh V C**

- GitHub: [@saisanthoshvc](https://github.com/saisanthoshvc)

---

## 🙏 Acknowledgments

- CMS for publishing HCC model specifications
- The healthcare data interoperability community
- Contributors and users of this library

---

<p align="center">
  Made with ❤️ for the healthcare community
</p>
