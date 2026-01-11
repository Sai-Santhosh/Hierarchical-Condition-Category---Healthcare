"""
Tests for Claims Filter

This test module covers:
- Filtering FHIR EOB data
- Filtering X12 837 claims data
- Custom CPT/HCPCS filtering
"""

import pytest
import importlib.resources
import json

from cms_hcc.filters.claims import apply_claim_filters
from cms_hcc.extractors.unified import extract_service_data_list


def load_sample_eob(casenum: int = 2) -> dict:
    """Load single EOB sample."""
    with importlib.resources.open_text('cms_hcc.samples', f'sample_eob_{casenum}.json') as f:
        return json.load(f)


def load_sample_eob_list() -> list:
    """Load list of EOB samples."""
    output = []
    with importlib.resources.open_text('cms_hcc.samples', 'sample_eob_200.ndjson') as f:
        for line in f:
            eob_data = json.loads(line)
            output.append(eob_data)

    for casenum in range(1, 4):
        eob_data = load_sample_eob(casenum)
        output.append(eob_data)

    return output


def load_sample_837(casenum: int = 0) -> str:
    """Load single 837 sample."""
    with importlib.resources.open_text('cms_hcc.samples', f'sample_837_{casenum}.txt') as f:
        return f.read()


def load_sample_837_list() -> list:
    """Load list of 837 samples."""
    output = []
    for casenum in range(0, 11):
        x12_data = load_sample_837(casenum)
        output.append(x12_data)
    return output


class TestEobFiltering:
    """Tests for FHIR EOB filtering."""

    def test_apply_filter_to_eobs(self):
        """Filter EOB service data."""
        eob_list = load_sample_eob_list()
        sld_list = extract_service_data_list(eob_list)
        filtered_sld_list = apply_claim_filters(sld_list)

        assert len(sld_list) == 204
        # After filtering, many ineligible services are removed
        assert len(filtered_sld_list) == 15

    def test_custom_cpt_filter(self):
        """Filter with custom professional CPT set."""
        eob_list = load_sample_eob_list()
        sld_list = extract_service_data_list(eob_list)
        filtered_sld_list = apply_claim_filters(
            sld_list, 
            professional_cpt=set(['E0570'])
        )

        assert len(filtered_sld_list) == 13


class TestX12837Filtering:
    """Tests for X12 837 claims filtering."""

    def test_apply_filter_to_837(self):
        """Filter 837 service data."""
        x12_list = load_sample_837_list()
        sld_list = extract_service_data_list(x12_list, format='837')
        filtered_sld_list = apply_claim_filters(sld_list)

        assert len(sld_list) == 39
        assert len(filtered_sld_list) == 35
