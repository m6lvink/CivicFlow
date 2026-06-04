# Two-stage XGBoost model: fast-track classifier plus duration regressor

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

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


