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

## Quick start

```powershell
# 1. Install
pip install -e .

# 2. Place the raw CSV
#    data/permits_raw.csv  (the Honolulu permits export, ~321 MB)

# 3. Copy .env.example -> .env and fill in OPENAI_API_KEY (needed for 'check --plans')
copy .env.example .env

# 4. Build the pipeline
civicflow clean          # 432K rows parsed -> models/clean.parquet
civicflow features       # contractor scores + feature matrix
civicflow train          # two-stage model -> models/

# 5. Use it
civicflow predict --permit examples/permit_solar.json
civicflow predict --permit examples/permit_new_building.json
civicflow check  --permit examples/permit_solar.json
civicflow check  --permit examples/permit_solar.json --plans myplans.pdf
civicflow eval   # metrics report
```

---

## Predict input format

Pass any subset of these fields as JSON. Missing fields fall back to training-time medians.

```json
{
  "commercialresidential": "Residential",
  "buildingpermittype": "4 - Addition, alteration or repair (no change in units)",
  "estimatedvalueofwork": 25000,
  "solar": true,
  "solarvpinstallation": true,
  "electricalwork": true,
  "alteration": true
}
```

The model's input is exactly the set of pre-filing fields the web form collects, so a request
built from the UI encodes cleanly (no silent unknowns). Query `GET /schema` for the exact
accepted categorical values and the full flag list.

**Key fields that most influence delay:**
- `commercialresidential`: Residential OTC rate 48%, Commercial 5.6%
- `solar` / `solarvpinstallation`: solar permits are largely same-day
- `alteration` / `newbuilding` / `demolition`: work type drives review-track routing
- `estimatedvalueofwork`

Three fields from earlier versions were **dropped** so reported metrics match production:
`processreviewtype` (the agency's routing decision, not known before filing),
`acceptedvalue` (a post-intake agency adjustment, ~= `estimatedvalueofwork`), and
`contractor_score` (not something an applicant can supply). A server-side contractor lookup is
planned but not yet a model input.

---

