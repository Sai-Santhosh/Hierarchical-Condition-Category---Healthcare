"""
Sample Data Manager

Provides access to bundled sample files for testing and demonstration:
- FHIR ExplanationOfBenefit (EOB) resources
- X12 837 Professional and Institutional claims
- X12 834 Benefit Enrollment transactions
"""

import importlib.resources
import json
from typing import Any

__all__ = [
    "SampleDataManager",
    "get_fhir_eob_sample",
    "get_fhir_eob_sample_list",
    "get_x12_837_sample",
    "get_x12_837_sample_list",
    "get_x12_834_sample",
    "list_all_samples",
]


class SampleDataManager:
    """
    Manager for accessing bundled sample data files.
    
    Provides static methods to load:
    - FHIR EOB resources (JSON/NDJSON)
    - X12 837 claims (TXT)
    - X12 834 enrollment (TXT)
    
    Example:
        >>> eob = SampleDataManager.get_fhir_eob(1)
        >>> claim = SampleDataManager.get_x12_837(0)
        >>> enrollment = SampleDataManager.get_x12_834(1)
    """

    @staticmethod
    def get_fhir_eob(index: int = 1) -> dict[str, Any]:
        """
        Load a single FHIR ExplanationOfBenefit sample.
        
        Args:
            index: Sample index (1-3 for individual, 200 for batch)
            
        Returns:
            Parsed EOB JSON as dictionary
            
        Raises:
            FileNotFoundError: If sample file doesn't exist
        """
        filename = f"sample_eob_{index}.json"
        try:
            with importlib.resources.open_text("cms_hcc.samples", filename) as f:
                return json.load(f)
        except FileNotFoundError:
            raise FileNotFoundError(
                f"Sample EOB file '{filename}' not found. "
                f"Available indices: 1-3 (individual) or 200 (batch NDJSON)"
            )

    @staticmethod
    def get_fhir_eob_list() -> list[dict[str, Any]]:
        """
        Load all FHIR EOB samples from the batch NDJSON file.
        
        Returns:
            List of parsed EOB dictionaries
        """
        eobs = []
        with importlib.resources.open_text("cms_hcc.samples", "sample_eob_200.ndjson") as f:
            for line in f:
                if line.strip():
                    eobs.append(json.loads(line))
        return eobs

    @staticmethod
    def get_x12_837(index: int = 0) -> str:
        """
        Load a single X12 837 claims sample.
        
        Args:
            index: Sample index (0-10)
            
        Returns:
            Raw X12 837 content as string
            
        Raises:
            FileNotFoundError: If sample file doesn't exist
        """
        filename = f"sample_837_{index}.txt"
        try:
            with importlib.resources.open_text("cms_hcc.samples", filename) as f:
                return f.read()
        except FileNotFoundError:
            raise FileNotFoundError(
                f"Sample 837 file '{filename}' not found. "
                f"Available indices: 0-10"
            )

    @staticmethod
    def get_x12_837_list() -> list[str]:
        """
        Load all X12 837 samples.
        
        Returns:
            List of raw X12 837 strings
        """
        claims = []
        for i in range(11):  # 0-10
            try:
                claims.append(SampleDataManager.get_x12_837(i))
            except FileNotFoundError:
                break
        return claims

    @staticmethod
    def get_x12_834(index: int = 1) -> str:
        """
        Load a single X12 834 enrollment sample.
        
        Args:
            index: Sample index (1-6)
            
        Returns:
            Raw X12 834 content as string
            
        Raises:
            FileNotFoundError: If sample file doesn't exist
        """
        # Handle different naming conventions
        if index < 10:
            filename = f"sample_834_0{index}.txt"
        else:
            filename = f"sample_834_{index}.txt"
        
        try:
            with importlib.resources.open_text("cms_hcc.samples", filename) as f:
                return f.read()
        except FileNotFoundError:
            raise FileNotFoundError(
                f"Sample 834 file '{filename}' not found. "
                f"Available indices: 1-6"
            )

    @staticmethod
    def list_samples() -> dict[str, list[str]]:
        """
        List all available sample files organized by type.
        
        Returns:
            Dictionary with keys 'fhir_eob', 'x12_837', 'x12_834'
            containing lists of available sample filenames
        """
        samples = {
            "fhir_eob": [],
            "x12_837": [],
            "x12_834": [],
        }
        
        try:
            files = importlib.resources.files("cms_hcc.samples")
            for item in files.iterdir():
                name = item.name
                if name.startswith("sample_eob_"):
                    samples["fhir_eob"].append(name)
                elif name.startswith("sample_837_"):
                    samples["x12_837"].append(name)
                elif name.startswith("sample_834_"):
                    samples["x12_834"].append(name)
        except Exception:
            pass
        
        return samples


# Convenience functions (module-level)
def get_fhir_eob_sample(index: int = 1) -> dict[str, Any]:
    """
    Load a single FHIR ExplanationOfBenefit sample.
    
    Args:
        index: Sample index (1-3 for individual, 200 for batch)
        
    Returns:
        Parsed EOB JSON as dictionary
    """
    return SampleDataManager.get_fhir_eob(index)


def get_fhir_eob_sample_list() -> list[dict[str, Any]]:
    """
    Load all FHIR EOB samples from the batch NDJSON file.
    
    Returns:
        List of parsed EOB dictionaries
    """
    return SampleDataManager.get_fhir_eob_list()


def get_x12_837_sample(index: int = 0) -> str:
    """
    Load a single X12 837 claims sample.
    
    Args:
        index: Sample index (0-10)
        
    Returns:
        Raw X12 837 content as string
    """
    return SampleDataManager.get_x12_837(index)


def get_x12_837_sample_list() -> list[str]:
    """
    Load all X12 837 samples.
    
    Returns:
        List of raw X12 837 strings
    """
    return SampleDataManager.get_x12_837_list()


def get_x12_834_sample(index: int = 1) -> str:
    """
    Load a single X12 834 enrollment sample.
    
    Args:
        index: Sample index (1-6)
        
    Returns:
        Raw X12 834 content as string
    """
    return SampleDataManager.get_x12_834(index)


def list_all_samples() -> dict[str, list[str]]:
    """
    List all available sample files organized by type.
    
    Returns:
        Dictionary with keys 'fhir_eob', 'x12_837', 'x12_834'
    """
    return SampleDataManager.list_samples()
