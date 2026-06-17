# CivicFlow


Full-stack AI civic-tech prototype for Honolulu building-permit delay prediction and pre-submission requirements review.
Built on 20 years of Honolulu DPP permit data (2005-2025, ~432K permits).

---

## What it does

| Command | What it does |
|---------|--------------|
| `civicflow predict` | Forecasts permit wait time + risk band (Fast / Normal / Slow / High-risk) with top delay drivers |
| `civicflow check`  | Grades a permit application against the Honolulu DPP checklist; detects missing sheets before you file |

The prediction model is a **two-stage XGBoost pipeline**:
- **Stage A** - fast-track classifier (44% of permits are same-day OTC)
- **Stage B** - duration regressor on review-required permits (`log1p(wait_days)`)

The model uses **only pre-filing fields an applicant can supply before submitting** (permit
type, commercial/residential, estimated value, work-type flags). Routing fields the agency
assigns after intake are excluded, so the reported metrics match what the shipped
form serves (train == serve).

Test-set metrics (held-out 2024-2025 data, 15,511 permits / 4,057 review-track):
- Stage A AUC: **0.951** (Avg Precision 0.957) - same-day OTC eligibility from work type
- Stage B MAE: **85.2 days**, Median-AE: **58.0 days**

Stage B only just edges the naive constant-mean baseline (86.4 days) and runs ~52 days
optimistic on average. Same-day eligibility (Stage A) is genuinely predictable; precise delay
duration (Stage B) is hard with pre-filing fields alone, and the model card reflects this.

---

