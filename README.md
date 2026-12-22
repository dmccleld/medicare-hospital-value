# Medicare Hospital Value: Does a Higher Price Buy Better Care?

An end-to-end analytics pipeline on about 1 million rows of public CMS data. It compares what Medicare actually pays each U.S. hospital with that hospital's quality rating.

**Headline finding:** higher-quality hospitals do not cost Medicare more. The lowest-rated (1-star) hospitals are the most expensive, about 6% above the national average for the same mix of cases. Across 2 to 5 stars, price is essentially flat (correlation −0.08).

---

## The question

Medicare publishes two kinds of data that are rarely put side by side:

- **Price:** what it paid each hospital in 2024 for each inpatient diagnosis group (DRG).
- **Quality:** each hospital's 1–5 overall star rating, along with mortality, readmission and patient-experience measures.

Joining them answers three questions:
1. Do better hospitals cost more?
2. How far do hospital list prices ("chargemaster" charges) drift from what is actually paid?
3. Which hospitals deliver high quality at below-average cost?

## Pipeline

```mermaid
flowchart LR
    A[CMS public CSVs<br/>9 files, ~1M rows] -->|ingest/download.sh| B[(Postgres<br/>raw schema<br/>all text)]
    B -->|dbt staging<br/>type, rename, null-out| C[stg_hospitals<br/>stg_drg_prices]
    C -->|dbt intermediate<br/>window functions| D[int_hospital_price_index]
    C --> E[fct_drg_markup]
    D --> F[fct_hospital_value]
    C --> F
    E & F --> G[Power BI / SQL analysis]
```

| Layer | Model | Grain | What it does |
|---|---|---|---|
| Staging | `stg_hospitals` | hospital | Types the star rating (`'Not Available'` → null), flags emergency services |
| Staging | `stg_drg_prices` | hospital × DRG | Types money as `numeric(12,2)` and keeps DRG codes as text to preserve leading zeros |
| Intermediate | `int_hospital_price_index` | hospital | Case-mix-adjusted price index (see the method below) |
| Mart | `fct_drg_markup` | hospital × DRG | Billed charges vs. actual payment (markup ratio) |
| Mart | `fct_hospital_value` | hospital | Price index + star rating → value segment |

**Tests (14):** unique and not-null keys, including a composite hospital × DRG key; accepted values for star ratings and segments; and a foreign-key `relationships` check from prices to hospitals.

## Method: a case-mix-adjusted price index

Comparing raw average payments is misleading. A cardiac-surgery center will always look more expensive than a community hospital that mostly treats pneumonia. So each hospital is compared with the national average **for the same DRGs**:

1. **National benchmark** for each DRG: the discharge-weighted average payment across all hospitals, computed with a window function (`sum(...) over (partition by drg_code)`).
2. **Hospital index** = actual payments ÷ what the same cases would have cost at national-average prices.

```
price_index = Σ(avg_payment × discharges) / Σ(national_avg_payment × discharges)
```

`1.00` means average, `1.20` means 20% more expensive and `0.85` means 15% cheaper. Weighted by expected dollars, the index averages exactly 1.000 nationally, which serves as a check on the math.

**Value segments** (only hospitals with ≥ 100 Medicare discharges and a star rating get one):

| | Price index < 1 | Price index ≥ 1 |
|---|---|---|
| **4–5 stars** | High value | Premium |
| **1–3 stars** | Budget | Poor value |

## Findings

### 1. Quality does not cost more, and the worst hospitals cost the most

| Stars | Hospitals | Avg price index | Median price index |
|---|---|---|---|
| 1 ★ | 147 | **1.059** | 0.943 |
| 2 ★ | 531 | 0.990 | 0.907 |
| 3 ★ | 789 | 0.954 | 0.889 |
| 4 ★ | 711 | **0.941** | 0.871 |
| 5 ★ | 271 | 0.953 | 0.886 |

The correlation between stars and price index is **−0.076**, which is very weak. One plausible explanation for the 1-star premium is that poor quality generates cost, through complications, longer stays and outlier payments.

### 2. List prices are about 4.5× what is actually paid

Across 145,879 hospital × DRG combinations, the median ratio of billed charges to actual payment is **4.48×**, and the highest is **34.8×**. In Illinois, for sepsis (DRG 871, Medicare's most common inpatient DRG), one hospital billed an average of **$126,579** and was paid **$15,041**, an 8.4× markup.

A high markup does not mean a high price: Medicare pays a largely fixed rate per DRG whatever the hospital bills. Chargemaster prices matter mainly for uninsured patients and as a starting point in commercial negotiations.

### 3. The exceptions are regulated prices

Rows where charges fall *below* payments are most common in **Maryland**, whose all-payer rate-setting system sets hospital prices across all payers, so charges and payments converge. The data surfaced this policy effect without it being looked for.

### 4. 700 hospitals are "high value"

That is 700 hospitals rated 4–5 stars with below-average prices. In the Chicago area, examples include Palos Community Hospital (index 0.75, 4★), Northwest Community Hospital (0.77, 4★) and Silver Cross Hospital (0.78, 5★).

All the numbers above come from [`analysis/findings.sql`](analysis/findings.sql).

## Caveats

- **52 hospitals (492 price rows) have no quality record.** They are probably closed, merged or renumbered between the 2024 claims year and the current hospital list. The marts use **left joins** so these rows stay visible (with null attributes) instead of silently disappearing. The `relationships` test reports them as a warning.
- **Campuses can share one Medicare ID.** For example, Northwestern Medicine Huntley Hospital appears to report under Northwestern Medicine McHenry's CCN, so the two cannot be separated.
- **Size is a confounder.** 5-star hospitals average about 3,100 Medicare discharges, compared with about 1,400 for 1-star hospitals. Scale may drive both quality and efficiency.
- **Averages vs. medians:** the 1-star average (1.059) is pulled up by a few very expensive hospitals; the median is 0.943. Both are reported.
- **Coverage:** these are Medicare fee-for-service inpatient stays only, and only DRGs with 11 or more discharges at a hospital (a CMS privacy threshold). Commercial prices are not included.
- **Time alignment:** payments are for calendar 2024; star ratings are the current CMS release.

## Reproduce it

Requirements: Postgres 14+, Python 3.10+.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

export PGHOST=localhost PGPORT=5432 PGUSER=... PGPASSWORD=...
./ingest/download.sh data/raw/latest          # ~280 MB from data.cms.gov
python ingest/load_cms.py data/raw/latest     # creates database cms_hospitals, schema raw

cp dbt/profiles.example.yml ~/.dbt/profiles.yml
cd dbt && dbt build                           # 5 models, 14 tests
```

The source URLs are in [`ingest/urls.txt`](ingest/urls.txt). CMS replaces files on each refresh, so newer downloads may need updated links.

## Data sources

All data is public, from the Centers for Medicare & Medicaid Services:
- [Provider Data Catalog: Hospitals](https://data.cms.gov/provider-data/topics/hospitals): general information and star ratings, Medicare spending per beneficiary, readmissions (HRRP), complications and deaths, HCAHPS, timely and effective care, unplanned visits.
- [Medicare Inpatient Hospitals by Provider and Service](https://data.cms.gov/provider-summary-by-type-of-service/medicare-inpatient-hospitals/medicare-inpatient-hospitals-by-provider-and-service), data year 2024.

## Next steps

- Model the long-format quality files (mortality, readmissions, HCAHPS) and test whether individual outcomes track price more closely than the composite star rating.
- Control for hospital size and teaching status before drawing conclusions about price and quality.
- A Power BI report: a price-vs-quality scatter plot, a state map, and a drill-through from hospital to DRG.
