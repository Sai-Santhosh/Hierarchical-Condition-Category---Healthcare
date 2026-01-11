"""
File Loading Utilities
======================

Functions for loading CMS reference data files with intelligent
path resolution.

Path Resolution Priority:
1. Absolute path (if provided, use directly)
2. Relative to current working directory
3. Bundled package data directory
"""

from typing import Set, Dict, Tuple
from pathlib import Path
import importlib.resources

from cms_hcc.schemas import ModelType


def resolve_data_file(file_path: str) -> str:
    """
    Resolve data file location with clear search priority.

    Args:
        file_path: Filename or path to the data file

    Returns:
        Full resolved path to the file

    Raises:
        FileNotFoundError: If file cannot be found in any location

    Example:
        >>> path = resolve_data_file("ra_dx_to_cc_2026.csv")
        >>> print(path)  # Returns bundled package path
        
        >>> path = resolve_data_file("/custom/path/data.csv")
        >>> print(path)  # Returns /custom/path/data.csv
    """
    path = Path(file_path)

    # 1. Absolute path - use directly
    if path.is_absolute():
        if path.exists():
            return str(path)
        raise FileNotFoundError(f"File not found: {path}")

    # 2. Relative to current working directory
    cwd_path = Path.cwd() / file_path
    if cwd_path.exists():
        return str(cwd_path)

    # 3. Bundled package data
    try:
        with importlib.resources.path("cms_hcc.reference_data", file_path) as pkg_path:
            if pkg_path.exists():
                return str(pkg_path)
    except (FileNotFoundError, TypeError):
        pass

    # Also check old package name for backwards compatibility
    try:
        with importlib.resources.path("hccinfhir.data", file_path) as pkg_path:
            if pkg_path.exists():
                return str(pkg_path)
    except (FileNotFoundError, TypeError, ModuleNotFoundError):
        pass

    raise FileNotFoundError(
        f"File '{file_path}' not found in:\n"
        f"  - Current directory: {Path.cwd()}\n"
        f"  - Package data: cms_hcc.reference_data"
    )


def load_procedure_filter(file_path: str) -> Set[str]:
    """
    Load eligible CPT/HCPCS procedure codes from CSV.

    Expected format: Single column with one code per line.

    Args:
        file_path: Path to the CSV file

    Returns:
        Set of eligible procedure codes

    Raises:
        FileNotFoundError: If file cannot be found
        RuntimeError: If file cannot be loaded
    """
    try:
        resolved_path = resolve_data_file(file_path)
        with open(resolved_path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError as e:
        raise FileNotFoundError(f"Could not load procedure filter file: {e}")
    except Exception as e:
        raise RuntimeError(f"Error loading file '{file_path}': {e}")

    return set(content.splitlines())


def load_diagnosis_mapping(file_path: str) -> Dict[Tuple[str, ModelType], Set[str]]:
    """
    Load ICD-10 to HCC mapping from CSV.

    Expected format: diagnosis_code,cc,model_name

    Args:
        file_path: Path to the CSV file

    Returns:
        Dict mapping (diagnosis_code, model_name) to set of HCC codes

    Raises:
        FileNotFoundError: If file cannot be found
        RuntimeError: If file cannot be loaded or parsed
    """
    mapping: Dict[Tuple[str, ModelType], Set[str]] = {}

    try:
        resolved_path = resolve_data_file(file_path)
        with open(resolved_path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError as e:
        raise FileNotFoundError(f"Could not load diagnosis mapping: {e}")
    except Exception as e:
        raise RuntimeError(f"Error loading mapping file '{file_path}': {e}")

    for line in content.splitlines()[1:]:  # Skip header
        try:
            diagnosis_code, cc, model_name = line.strip().split(",")
            key = (diagnosis_code, model_name)
            if key not in mapping:
                mapping[key] = {cc}
            else:
                mapping[key].add(cc)
        except ValueError:
            continue  # Skip malformed lines

    return mapping


def load_hierarchy_rules(file_path: str) -> Dict[Tuple[str, ModelType], Set[str]]:
    """
    Load HCC hierarchy rules from CSV.

    Expected format: cc_parent,cc_child,model_domain,model_version,...

    Args:
        file_path: Path to the CSV file

    Returns:
        Dict mapping (parent_cc, model_name) to set of child HCC codes

    Raises:
        FileNotFoundError: If file cannot be found
        RuntimeError: If file cannot be loaded or parsed
    """
    hierarchies: Dict[Tuple[str, ModelType], Set[str]] = {}

    try:
        resolved_path = resolve_data_file(file_path)
        with open(resolved_path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError as e:
        raise FileNotFoundError(f"Could not load hierarchies: {e}")
    except Exception as e:
        raise RuntimeError(f"Error loading hierarchies file '{file_path}': {e}")

    for line in content.splitlines()[1:]:  # Skip header
        try:
            parts = line.strip().split(",")
            cc_parent, cc_child = parts[0], parts[1]
            model_domain, model_version = parts[2], parts[3]

            # Construct model name
            if model_domain == "ESRD":
                model_name = f"CMS-HCC {model_domain} Model {model_version}"
            else:
                model_name = f"{model_domain} Model {model_version}"

            key = (cc_parent, model_name)
            if key not in hierarchies:
                hierarchies[key] = {cc_child}
            else:
                hierarchies[key].add(cc_child)
        except (ValueError, IndexError):
            continue

    return hierarchies


def load_chronic_indicators(file_path: str) -> Dict[Tuple[str, ModelType], bool]:
    """
    Load HCC chronic condition indicators from CSV.

    Expected format: hcc,is_chronic,model_version,model_domain

    Args:
        file_path: Path to the CSV file

    Returns:
        Dict mapping (hcc, model_name) to boolean chronic indicator

    Raises:
        FileNotFoundError: If file cannot be found
        RuntimeError: If file cannot be loaded or parsed
    """
    mapping: Dict[Tuple[str, ModelType], bool] = {}

    try:
        resolved_path = resolve_data_file(file_path)
        with open(resolved_path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError as e:
        raise FileNotFoundError(f"Could not load chronic indicators: {e}")
    except Exception as e:
        raise RuntimeError(f"Error loading file '{file_path}': {e}")

    for line in content.splitlines()[1:]:  # Skip header
        try:
            hcc, is_chronic, model_version, model_domain = line.strip().split(",")
            cc = hcc.replace("HCC", "")
            model_name = f"{model_domain} Model {model_version}"
            key = (cc, model_name)
            if key not in mapping:
                mapping[key] = is_chronic == "Y"
        except ValueError:
            continue

    return mapping


def load_coefficients(file_path: str) -> Dict[Tuple[str, ModelType], float]:
    """
    Load model coefficients from CSV.

    Expected format: coefficient,value,model_domain,model_version

    Args:
        file_path: Path to the CSV file

    Returns:
        Dict mapping (coefficient_name, model_name) to float value

    Raises:
        FileNotFoundError: If file cannot be found
        RuntimeError: If file cannot be loaded or parsed
    """
    coefficients: Dict[Tuple[str, ModelType], float] = {}

    try:
        resolved_path = resolve_data_file(file_path)
        with open(resolved_path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError as e:
        raise FileNotFoundError(f"Could not load coefficients: {e}")
    except Exception as e:
        raise RuntimeError(f"Error loading coefficients file '{file_path}': {e}")

    for line in content.splitlines()[1:]:  # Skip header
        try:
            parts = line.strip().split(",")
            coefficient, value = parts[0], parts[1]
            model_domain, model_version = parts[2], parts[3]

            # Construct model name
            if model_domain == "ESRD":
                model_name = f"CMS-HCC {model_domain} Model V{model_version[-2:]}"
            else:
                model_name = f"{model_domain} Model V{model_version[-2:]}"

            key = (coefficient.lower(), model_name)
            coefficients[key] = float(value)
        except (ValueError, IndexError):
            continue

    return coefficients


def load_labels(file_path: str) -> Dict[Tuple[str, ModelType], str]:
    """
    Load HCC labels (descriptions) from CSV.

    Expected format: cc,label,model_domain,model_version,...

    Args:
        file_path: Path to the CSV file

    Returns:
        Dict mapping (cc, model_name) to label string

    Raises:
        FileNotFoundError: If file cannot be found
        RuntimeError: If file cannot be loaded or parsed
    """
    labels: Dict[Tuple[str, ModelType], str] = {}

    try:
        resolved_path = resolve_data_file(file_path)
        with open(resolved_path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError as e:
        raise FileNotFoundError(f"Could not load labels: {e}")
    except Exception as e:
        raise RuntimeError(f"Error loading labels file '{file_path}': {e}")

    for line in content.splitlines()[1:]:  # Skip header
        try:
            parts = line.strip().split(",")
            if len(parts) < 4:
                continue

            cc_raw, label = parts[0], parts[1]
            model_domain, model_version = parts[2], parts[3]

            # Strip HCC prefix
            cc = cc_raw.replace("HCC", "").replace("RxHCC", "")

            # Handle quoted labels with commas
            if label.startswith('"'):
                label_parts = [label]
                for i, p in enumerate(parts[2:], start=2):
                    if p.endswith('"'):
                        label_parts.append(p)
                        model_domain = parts[i + 1] if len(parts) > i + 1 else ""
                        model_version = parts[i + 2] if len(parts) > i + 2 else ""
                        break
                    label_parts.append(p)
                label = ",".join(label_parts).strip('"')

            # Construct model name
            if model_domain == "ESRD":
                model_name = f"CMS-HCC {model_domain} Model {model_version}"
            else:
                model_name = f"{model_domain} Model {model_version}"

            key = (cc, model_name)
            if key not in labels:
                labels[key] = label
        except (ValueError, IndexError):
            continue

    return labels


def load_race_ethnicity(file_path: str = "ph_race_and_ethnicity_cdc_v1.3.csv") -> Dict[str, str]:
    """
    Load CDC race and ethnicity codes from CSV.

    Expected format: Concept Code,Hierarchical Property,Concept Name,...

    Args:
        file_path: Path to the CSV file

    Returns:
        Dict mapping concept code to concept name

    Raises:
        FileNotFoundError: If file cannot be found
        RuntimeError: If file cannot be loaded or parsed
    """
    mapping: Dict[str, str] = {}

    try:
        resolved_path = resolve_data_file(file_path)
        with open(resolved_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except FileNotFoundError as e:
        raise FileNotFoundError(f"Could not load race/ethnicity mapping: {e}")
    except Exception as e:
        raise RuntimeError(f"Error loading file '{file_path}': {e}")

    for line in content.splitlines()[1:]:  # Skip header
        try:
            parts = line.split(",")
            if len(parts) >= 3:
                concept_code = parts[0].strip()
                concept_name = parts[2].strip()
                if concept_code and concept_name:
                    mapping[concept_code] = concept_name
        except (ValueError, IndexError):
            continue

    return mapping


# =============================================================================
# Backwards Compatibility Aliases
# =============================================================================

load_proc_filtering = load_procedure_filter
load_dx_to_cc_mapping = load_diagnosis_mapping
load_hierarchies = load_hierarchy_rules
load_is_chronic = load_chronic_indicators
