# Feature matrix assembly for training and single-permit inference

from __future__ import annotations
from civicflow.config import FLAG_COLS, LEAKAGE_COLS, NON_FEATURE_FLAGS
import re
from typing import Any, Dict, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.preprocessing import OrdinalEncoder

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


# Helpers

_REGION_RE = re.compile(r"/\s*([^/]+?)\s*\d{5}")  # "/ Waialae Kahala 96816" -> "Waialae Kahala"


def _extract_region(addr: pd.Series) -> pd.Series:
    return addr.fillna("").str.extract(_REGION_RE, expand=False).fillna("Unknown")


def _safe_col(df: pd.DataFrame, col: str) -> pd.Series:
    return df[col] if col in df.columns else pd.Series(np.nan, index=df.index, name=col)


# Main builder


def build_features(
    df: pd.DataFrame,
    fit_mask: Optional[pd.Series] = None,
) -> Tuple[pd.DataFrame, pd.Series, pd.Series, Dict[str, Any]]:
    # Sanity: assert no leakage columns sneak in
    leaked = [c for c in LEAKAGE_COLS if c in df.columns]
    if leaked:
        # Exclude unknown categoricals; they should never reach feature assembly
        df = df.drop(columns=leaked)

    # region was removed; user addresses may not match trained regions
    df = df.copy()

    cat_cols_present = [c for c in _CAT_COLS if c in df.columns]
    num_cols_present = [c for c in _NUM_COLS if c in df.columns]
    flag_cols_present = [c for c in _FLAG_FEATURE_COLS if c in df.columns]

    # Fit encoders/medians on training rows when provided to avoid leakage
    fit_rows = df if fit_mask is None else df.loc[fit_mask]

    # Encode categoricals
    enc = OrdinalEncoder(
        handle_unknown="use_encoded_value",
        unknown_value=-1,
        dtype=np.float32,
    )
    # fillna before astype: astype(str) would turn NaN into the literal "nan",
    # so the documented "Unknown" bucket must be filled first
    cat_data = df[cat_cols_present].fillna("Unknown").astype(str)
    enc.fit(fit_rows[cat_cols_present].fillna("Unknown").astype(str))
    cat_encoded = pd.DataFrame(
        enc.transform(cat_data),
        columns=cat_cols_present,
        index=df.index,
    )

    # Numeric: fill NaN with median (computed from fit rows)
    num_data = df[num_cols_present].astype(float)
    num_medians = fit_rows[num_cols_present].astype(float).median()
    num_data = num_data.fillna(num_medians)

    # Flag columns: bool -> int
    flag_data = df[flag_cols_present].astype(int)

    # Assemble
    X = pd.concat([cat_encoded, num_data, flag_data], axis=1)

    # Safety: assert LEAKAGE_COLS are not in X
    bad = [c for c in LEAKAGE_COLS if c in X.columns]
    assert not bad, f"Leakage columns found in feature matrix: {bad}"

    y_class = df["is_fast_track"].astype(int)
    y_reg = np.log1p(df["wait_days"])

    encoders = {
        "ordinal_encoder": enc,
        "cat_cols": cat_cols_present,
        "num_cols": num_cols_present,
        "flag_cols": flag_cols_present,
        "num_medians": num_medians.to_dict(),
    }

    return X, y_class, y_reg, encoders


