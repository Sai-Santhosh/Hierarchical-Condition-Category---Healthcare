"""
HCC Hierarchy Rules
===================

Applies hierarchical rules to HCC sets.

When a parent HCC is present, its child HCCs are removed from
the active set to prevent double-counting.
"""

from typing import Dict, Set, Tuple

from cms_hcc.schemas import ModelType


def apply_hierarchy_rules(
    hcc_set: Set[str],
    model: ModelType,
    hierarchy_rules: Dict[Tuple[str, ModelType], Set[str]],
) -> Set[str]:
    """
    Apply hierarchical rules to a set of HCCs.

    When a parent HCC is present, its child HCCs are removed.
    Also applies model-specific special rules.

    Args:
        hcc_set: Set of active HCC codes
        model: HCC model to use
        hierarchy_rules: Hierarchy mapping dictionary

    Returns:
        HCC set with hierarchy rules applied

    Example:
        >>> hcc_set = {"17", "18", "19"}  # Cancer hierarchy
        >>> result = apply_hierarchy_rules(hcc_set, "CMS-HCC Model V28", rules)
        >>> # If 17 is parent of 18 and 19, result = {"17"}
    """
    # Make a copy to avoid modifying input
    result = set(hcc_set)

    # Model-specific pre-processing rules
    if model == "CMS-HCC Model V28":
        # V28: Remove HCC 223 if no related HCCs present
        if "223" in result and not any(
            cc in result for cc in ["221", "222", "224", "225", "226"]
        ):
            result.remove("223")

    elif model == "CMS-HCC ESRD Model V21":
        # V21: Remove HCC 134
        if "134" in result:
            result.remove("134")

    elif model == "CMS-HCC ESRD Model V24":
        # V24: Remove HCCs 134-137
        for cc in ["134", "135", "136", "137"]:
            if cc in result:
                result.remove(cc)

    # Track HCCs to remove
    to_remove = set()

    # Apply parent-child hierarchies
    for hcc in result:
        hierarchy_key = (hcc, model)
        if hierarchy_key in hierarchy_rules:
            # Parent exists - mark all child HCCs for removal
            child_hccs = hierarchy_rules[hierarchy_key]
            to_remove.update(child_hccs & result)

    # Remove hierarchically suppressed HCCs
    return result - to_remove


# Backwards compatibility alias
apply_hierarchies = apply_hierarchy_rules
