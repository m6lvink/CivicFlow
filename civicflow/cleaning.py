# Raw CSV loading and cleanup for model training

from __future__ import annotations
import re
import pandas as pd

# Currency conversion

_CURRENCY_STRIP = re.compile(r"[\$,\s]")


def _parse_currency(s: pd.Series) -> pd.Series:
    cleaned = (
        s.astype(str)
        .str.replace(_CURRENCY_STRIP, "", regex=True)
    )
    # astype(str) converts None/NaN -> 'None'/'nan'; normalize both to NaN
    # .where avoids a FutureWarning about object downcasting
    null_mask = cleaned.isin({"", "nan", "None", "NaN"})
    cleaned = cleaned.where(~null_mask)   # Positions where True -> NaN
    return pd.to_numeric(cleaned, errors="coerce")


# Flag (Y/N) conversion


def _parse_flag(s: pd.Series) -> pd.Series:
    return s.str.upper().eq("Y")


# Numeric string columns

_NUMERIC_COLS = [
    "totalfloorarea",
    "existingfloorarea",
    "newfloorarea",
    "numroomsadd",
    "numroomsdel",
    "numunitsadd",
    "numunitsdel",
    "finalstories",
]


