# Contractor parsing and leakage-safe credit scoring

from __future__ import annotations
import re
from typing import Optional
import pandas as pd

# Parsing patterns

# License number: "State Lic: CT31046" or "State Lic: B18399" (alphanumeric)
_LIC_RE = re.compile(r"State\s+Lic:\s*([A-Za-z0-9]+)", re.I)

# Internal system ID: "ID: 41043291"
_ID_RE = re.compile(r"\bID:\s*(\d+)", re.I)

# Strip "c/o: ..." suffix from the company name (case-insensitive)
_CO_RE = re.compile(r"\s+c/o:.*$", re.I)

# Trailing asterisks / punctuation artefacts
_TRAIL_JUNK = re.compile(r"[\s*]+$")


def _parse_one(raw: Optional[str]) -> tuple[Optional[str], Optional[str], Optional[str]]:
    if not isinstance(raw, str) or not raw.strip():
        return None, None, None

    # name - first line (before literal \n embedded in the CSV field)
    name_raw = raw.split("\n")[0].strip()
    name_raw = _CO_RE.sub("", name_raw)   # Remove "c/o: ..."
    name_raw = _TRAIL_JUNK.sub("", name_raw)
    name = name_raw if name_raw and name_raw.upper() not in ("NONE", "N/A", "") else None

    # License
    m = _LIC_RE.search(raw)
    license_num = m.group(1).strip() if m and m.group(1).strip() else None

    # Internal ID (fallback join key)
    m2 = _ID_RE.search(raw)
    internal_id = m2.group(1) if m2 else None

    return name, license_num, internal_id


def extract_contractor_info(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    parsed = df["contractor"].map(_parse_one)
    df["contractor_name"] = parsed.map(lambda t: t[0])
    df["contractor_license"] = parsed.map(lambda t: t[1])
    df["contractor_id_num"] = parsed.map(lambda t: t[2])

    # Only a real primary name may validate the internal ID as a join key
    # Specialty fallback names are display-only
    primary_has_name = df["contractor_name"].notna()

    # Fallback: fill from specialty contractor columns when primary is blank
    for _col in ("contractorelectrical", "contractorplumbing"):
        if _col in df.columns:
            mask = df["contractor_name"].isna() & df[_col].notna()
            df.loc[mask, "contractor_name"] = (
                df.loc[mask, _col]
                .str.strip()
                .replace({"NONE": None, "": None})
            )

    # Prefer license; fall back to internal ID only with a real primary name
    # Shared default IDs get neutral prior, not fabricated history
    df["contractor_key"] = df["contractor_license"].combine_first(
        df["contractor_id_num"].where(primary_has_name)
    )

    return df


