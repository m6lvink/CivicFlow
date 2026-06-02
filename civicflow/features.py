# Feature matrix assembly for training and single-permit inference

from __future__ import annotations
from civicflow.config import FLAG_COLS, LEAKAGE_COLS, NON_FEATURE_FLAGS

# Categorical columns encoded for the serve-aligned contract
# Excludes free text and UI-uncollected fields that caused serve-time metric collapse
_CAT_COLS = [
    "buildingpermittype",
    "commercialresidential",
]

# Numeric columns kept as-is; NaN becomes the fit-time median
# Only `estimatedvalueofwork` is collected reliably by the UI
_NUM_COLS = [
    "estimatedvalueofwork",
]

# Work-type boolean flags (already bool in the cleaned df); exclude leakage cols
# and non-feature gov markers so the model's flags match the UI's checkboxes
_FLAG_FEATURE_COLS = [
    c for c in FLAG_COLS if c not in LEAKAGE_COLS and c not in NON_FEATURE_FLAGS
]

# Region extracted from address; retained only for old encoder compatibility
_REGION_COL = "region"


