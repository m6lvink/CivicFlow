# Requirements checker: deterministic metadata mode plus optional vision review

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from civicflow.agent.checklist import REQUIREMENTS, get_applicable_requirements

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


# Metadata-only check, no LLM call


def _deterministic_check(permit: Dict[str, Any]) -> RequirementsReport:
    applicable = get_applicable_requirements(permit)
    permit_type = permit.get("buildingpermittype", "Unknown")
    cr = permit.get("commercialresidential", "Unknown")
    permit_summary = f"{cr} permit: type {permit_type}"

    findings: List[Finding] = []
    for req in applicable:
        # Only structural field issues can be flagged deterministically
        # Most plan-level checks need vision, so mark them FLAG
        status = "FLAG"
        rationale = "Plan review required; upload plan documents to verify."

        if req["id"] == "U-001":
            # Check applicant name present
            if (permit.get("applicant") or "").strip():
                status, rationale = "PASS", "Applicant name present in record."
            else:
                status, rationale = "FLAG", "No applicant name found in permit record."

        elif req["id"] == "U-002":
            # Ownership docs can't be verified from metadata alone
            status, rationale = "FLAG", "Ownership documents cannot be verified from metadata."

        elif req["id"] == "NB-001" or req["id"] == "NB-002" or req["id"] == "NB-003":
            # Very low estimated value for new building is suspicious
            ev = _coerce_money(permit.get("estimatedvalueofwork"))
            if ev is not None and ev > 5000:
                status, rationale = "FLAG", "Estimated value present; structural docs need plan review."
            else:
                status, rationale = "FAIL", "Estimated value missing or suspiciously low for new building."

        elif req["id"] in ("PV-001", "PV-002", "PV-003", "PV-005"):
            # Solar: check planmaker name present
            if (permit.get("planmaker") or "").strip():
                status, rationale = "FLAG", "Planmaker listed; verify solar plan sheets via document upload."
            else:
                status, rationale = "FAIL", "No planmaker listed; solar permit plans may be missing."

        findings.append(
            Finding(
                req_id=req["id"],
                description=req["description"],
                status=status,
                rationale=rationale,
            )
        )

    return RequirementsReport(
        permit_summary=permit_summary,
        findings=findings,
        overall_status=_overall_status(findings, applicable),
        metadata_mode=True,
        warnings=[
            "Running in metadata-only mode. Upload plan documents via --plans for full vision review."
        ],
    )


