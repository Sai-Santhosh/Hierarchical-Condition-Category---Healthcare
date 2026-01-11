"""
Unified Extraction Interface
============================

Provides a single entry point for extracting service-level data
from multiple healthcare data formats.
"""

from typing import Union, List, Literal

from cms_hcc.schemas import ServiceRecord
from cms_hcc.extractors.x12_837 import parse_x12_837
from cms_hcc.extractors.fhir import parse_fhir_eob


DataFormat = Literal["837", "fhir"]


def extract_services(
    data: Union[str, dict],
    format: DataFormat = "fhir",
) -> List[ServiceRecord]:
    """
    Extract service-level data from a single healthcare data source.

    This function provides a unified interface for extracting service records
    from either FHIR EOB resources or X12 837 claims.

    Args:
        data: Input data - string for X12 837, dict for FHIR EOB
        format: Data format - "837" for X12 claims, "fhir" for FHIR resources

    Returns:
        List of ServiceRecord objects

    Raises:
        TypeError: If data type doesn't match format
        ValueError: If format is invalid or data cannot be parsed

    Example:
        >>> # Parse X12 837 claim
        >>> services = extract_services(x12_content, format="837")
        
        >>> # Parse FHIR EOB
        >>> services = extract_services(eob_dict, format="fhir")
    """
    if data is None:
        raise TypeError("Input data cannot be None")

    if format == "837":
        if not isinstance(data, str) or data == "":
            raise TypeError(f"X12 837 format requires non-empty string, got {type(data).__name__}")
        return parse_x12_837(data)

    elif format == "fhir":
        if not isinstance(data, dict) or data == {}:
            raise TypeError(f"FHIR format requires non-empty dict, got {type(data).__name__}")
        return parse_fhir_eob(data)

    else:
        raise ValueError(f'Format must be "837" or "fhir", got "{format}"')


def extract_services_batch(
    data_list: Union[List[str], List[dict]],
    format: DataFormat = "fhir",
) -> List[ServiceRecord]:
    """
    Extract service-level data from multiple healthcare data sources.

    Processes a batch of data sources and returns a combined list of
    service records. Invalid items are skipped with a warning.

    Args:
        data_list: List of data sources (strings for 837, dicts for FHIR)
        format: Data format for all items in the list

    Returns:
        Combined list of ServiceRecord objects from all sources

    Example:
        >>> # Process multiple EOB resources
        >>> all_services = extract_services_batch(eob_list, format="fhir")
        
        >>> # Process multiple 837 files
        >>> all_services = extract_services_batch(claim_files, format="837")
    """
    all_services = []

    for item in data_list:
        try:
            services = extract_services(item, format)
            all_services.extend(services)
        except TypeError as e:
            print(f"Warning: Skipping invalid data type: {e}")
        except ValueError as e:
            print(f"Warning: Skipping invalid data: {e}")

    return all_services


# Backwards compatibility aliases
extract_sld = extract_services
extract_sld_list = extract_services_batch
