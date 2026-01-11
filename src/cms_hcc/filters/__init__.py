"""
Claims Filters
==============

CMS-compliant claim filtering logic for risk adjustment.

The filter module applies CMS eligibility rules to identify claims
that are valid for HCC risk adjustment calculations.
"""

from cms_hcc.filters.claims import filter_eligible_claims, apply_filter

__all__ = ["filter_eligible_claims", "apply_filter"]
