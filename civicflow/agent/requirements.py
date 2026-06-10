# Requirements checker: deterministic metadata mode plus optional vision review

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# Try to import the OpenAI SDK; degrade gracefully if not available or no key

try:
    from openai import OpenAI

    _OPENAI_AVAILABLE = True
except ImportError:
    _OPENAI_AVAILABLE = False


# Data types


@dataclass
class Finding:
    req_id: str
    description: str
    status: str  # "PASS" | "FLAG" | "FAIL" | "N/A"
    rationale: str = ""


@dataclass
class RequirementsReport:
    permit_summary: str
    findings: List[Finding] = field(default_factory=list)
    overall_status: str = "UNKNOWN"  # "READY" | "REVIEW" | "INCOMPLETE"
    metadata_mode: bool = True       # True = no vision, False = vision used
    warnings: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "overall_status": self.overall_status,
            "permit_summary": self.permit_summary,
            "metadata_mode": self.metadata_mode,
            "findings": [
                {
                    "id": f.req_id,
                    "description": f.description,
                    "status": f.status,
                    "rationale": f.rationale,
                }
                for f in self.findings
            ],
            "warnings": self.warnings,
        }

    def summary_table(self) -> str:
        lines = [
            f"{'ID':<8} {'Status':<10} Description",
            "-" * 80,
        ]
        for f in self.findings:
            icon = {"PASS": "OK", "FLAG": "(!)", "FAIL": "X", "N/A": " "}.get(f.status, "?")
            lines.append(f"{f.req_id:<8} {icon} {f.status:<8}  {f.description[:60]}")
            if f.rationale:
                lines.append(f"{'':>20}{f.rationale[:60]}")
        lines.append(f"\nOverall: {self.overall_status}")
        return "\n".join(lines)


# Helpers


def _coerce_money(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(str(value).replace("$", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _overall_status(
    findings: List[Finding], requirements: List[Dict[str, Any]]
) -> str:
    required_by_id = {
        requirement["id"]: requirement.get("required", True)
        for requirement in requirements
    }
    if any(
        finding.status == "FAIL" and required_by_id.get(finding.req_id, True)
        for finding in findings
    ):
        return "INCOMPLETE"
    if any(finding.status in {"FAIL", "FLAG"} for finding in findings):
        return "REVIEW"
    return "READY"


