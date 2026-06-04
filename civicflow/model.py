# Two-stage XGBoost model: fast-track classifier plus duration regressor

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
from civicflow.config import (
    MODELS_DIR,
    ENCODER_FILE,
    FEATURES_PARQUET,
    REGRESSOR_WINSOR_QUANTILE,
    RISK_BANDS,
    STAGE_A_MODEL,
    STAGE_B_MODEL,
    TRAIN_CUTOFF_YEAR,
    VAL_CUTOFF_YEAR,
)

# Data classes


@dataclass
class PredictionResult:
    expected_wait_days: float
    risk_band: str
    fast_track_probability: float
    top_factors: List[Dict[str, Any]] = field(default_factory=list)
    confidence_low: float = 0.0    # 10th-percentile estimate
    confidence_high: float = 0.0   # 90th-percentile estimate

    def as_dict(self) -> Dict[str, Any]:
        return {
            "expected_wait_days": round(self.expected_wait_days, 1),
            "risk_band": self.risk_band,
            "fast_track_probability": round(self.fast_track_probability, 3),
            "confidence_interval_days": {
                "low": round(self.confidence_low, 1),
                "high": round(self.confidence_high, 1),
            },
            "top_factors": self.top_factors,
        }


# Train / eval helpers


def _time_split(
    X: pd.DataFrame,
    y_class: pd.Series,
    y_reg: pd.Series,
    filed_years: pd.Series,
) -> Tuple[Tuple, Tuple, Tuple]:
    tr = filed_years <= TRAIN_CUTOFF_YEAR
    va = filed_years == VAL_CUTOFF_YEAR
    te = filed_years > VAL_CUTOFF_YEAR

    def _split(mask):
        return X[mask], y_class[mask], y_reg[mask]

    return _split(tr), _split(va), _split(te)


def _risk_band(days: float) -> str:
    for band, (lo, hi) in RISK_BANDS.items():
        if lo <= days < hi:
            return band
    return "High-risk"


def _feature_importance(model: Any, feature_names: List[str], top_n: int = 10) -> List[Dict]:
    try:
        scores = model.feature_importances_
        pairs = sorted(zip(feature_names, scores), key=lambda x: -x[1])[:top_n]
        return [{"feature": f, "importance": round(float(s), 4)} for f, s in pairs]
    except Exception:
        return []


