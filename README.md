# University Credit Spend Analytics Platform
**U.S. Bank VCF (Tab-Delimited) + University FOAPAL + AWS S3 + Snowflake + dbt Core + Sigma + Git CI/CD**

Production-grade **5-year Data Engineer** portfolio implementation designed for a **Snowflake Free Trial** + **7-day AWS Cloud window** (with an automatic Snowflake Internal Stage fallback once your 7-day AWS access ends).

---

## End-to-End Architecture Summary
- **Source Feeds:**
  - **U.S. Bank VCF (Visa Commercial Format 4.x):** Tab-delimited, heterogeneous multi-record files (`HDR`, `T6` Company, `T10` Org, `T4` Cardholder, `T3` Card Account, `T11` Billing Cycle, `T1` Account Balance, `T5` Card Transaction, `T7` Line Item, `TRL` Trailer control totals).
  - **University ERP / FOAPAL Reference:** Chart-of-accounts mapping (`Fund`, `Organization`, `Account`, `Program`, `Activity`, `Location`) with **Department -> College -> University** hierarchy.
- **Cloud Landing (AWS S3 -> Snowflake `RAW`):**
  - Daily VCF & FOAPAL batches land in **AWS S3** (or `@RAW.VCF_INTERNAL_STAGE` fallback).
  - Snowflake `STORAGE INTEGRATION` + External Stage + `COPY INTO` / Snowpipe loads lines schema-agnostically into `RAW.VCF_RAW_LINES` with `METADATA$FILENAME` and `METADATA$FILE_ROW_NUMBER`.
  - A **Snowflake Stream + Task** invoking a **Snowpark Python** stored procedure (`RAW.SP_PARSE_VCF_BATCH`) splits lines by VCF record type code into typed `RAW` tables, validates `HDR`/`TRL` counts and spend sums in `RAW.BATCH_CONTROL_AUDIT`, and quarantines malformed rows in `RAW.VCF_QUARANTINE`.
- **4-Layer dbt Core Pipeline (`dbt_univ_spend/`):**
  1. **RAW (`UNIV_SPEND_*.RAW`):** Typed VCF entities + FOAPAL landing.
  2. **STAGING (`stg_*` views):** 1-to-1 type casting, posting-date normalization, natural-key deduplication, `dbt source freshness`.
  3. **INTERMEDIATE (`int_*` + `snapshots`):** Joins VCF spend with **FOAPAL** segments, resolves **Department -> College -> University** hierarchy, maintains **SCD Type 2** history (`snap_cardholders`, `snap_foapal_org`), and flags policy exceptions (unmapped FOAPAL, split transactions, weekend spend).
  4. **GOLD (`dim_*`, `fct_*`, `mart_*`):** Incremental `fct_card_spend` (clustered by `posting_date`), `fct_daily_balances`, conformed dimensions, plus `mart_college_spend_summary`, `mart_university_spend_overview`, and `mart_finops_observability`.
- **Governance & FinOps (Snowflake Native + dbt):**
  - RBAC roles (`UNIV_LOADER_ROLE`, `UNIV_TRANSFORM_ROLE`, `UNIV_COLLEGE_ANALYST_ROLE`, `UNIV_EXEC_ROLE`, `SIGMA_BI_ROLE`).
  - **Dynamic Data Masking** on card/account tokens and cardholder emails; **Row Access Policies** scoping `UNIV_COLLEGE_ANALYST_ROLE` to assigned `college_code`.
  - Isolated `X-Small` warehouses (`INGEST_WH`, `DBT_WH`, `SIGMA_WH`) with `AUTO_SUSPEND = 60` + Resource Monitors.
  - Singular `dbt test` reconciliation verifying `SUM(GOLD)` equals `RAW` VCF `TRL` control totals.
- **BI & CI/CD:**
  - **Sigma Computing:** Live workbook drill-down (**University -> College -> Department -> FOAPAL -> Cardholder -> Transaction**) + FinOps/Quality monitor.
  - **Git + GitHub Actions:** PR Slim CI using **Snowflake Zero-Copy Cloning** (`UNIV_SPEND_CI_PR_<n>`) + `sqlfluff` + `dbt build --defer`, plus automated CD to `PROD`.

---

## 7-Day AWS + Snowflake Trial Execution Plan

| Day | Focus | Key Deliverable |
| :--- | :--- | :--- |
| **Day 1** | Local Generation + Snowflake Setup | Run `generate_univ_vcf_data.py`, create `DEV`/`TEST`/`PROD` DBs, RBAC, warehouses, and Resource Monitor (`snowflake/01_*.sql`). |
| **Day 2** | AWS S3 + Snowflake Integration | Create S3 bucket, configure IAM Role + Snowflake `STORAGE INTEGRATION`, run `snowflake/02_*.sql` + upload Day 1 VCF/FOAPAL via `upload_and_ingest.py --mode s3`. |
| **Day 3** | Snowpark VCF Parser + Governance | Deploy `snowflake/03_*.sql` (Stream + Task + Snowpark Python parser) and `snowflake/04_*.sql` (Dynamic Masking & Row Access Policies). |
| **Day 4** | dbt 4-Layer Build + Day 2 SCD2 | Run `dbt deps`, `dbt source freshness`, `dbt snapshot`, `dbt build` on Day 1, then load Day 2 SCD2 batch and verify `DBT_VALID_FROM`/`DBT_VALID_TO`. |
| **Day 5** | Day 3 Quality Gate + Time Travel | Load Day 3 defect batch (bad trailer total, unknown `T99` app code, unmapped FOAPAL), verify `RAW.VCF_QUARANTINE` + `dbt test` failure catch, test Time Travel & Cloning. |
| **Day 6** | Sigma Computing Live Workbooks | Connect Sigma (14-day trial) to `SIGMA_WH` & `GOLD` views (`snowflake/05_*.sql`), build Executive/College/FinOps workbooks, verify Row Access Policy filtering, export screenshots. |
| **Day 7** | Git + GitHub Actions CI/CD | Push to GitHub with Secrets, open a PR to trigger `.github/workflows/ci_pr.yml` (Zero-Copy Clone + Slim CI), merge to `main` to run `cd_prod.yml`. *(Switch `.env` `INGEST_MODE=internal` after Day 7 if AWS closes.)* |

---

## Quick Start (Local & Docker)

```powershell
# 1. Generate Day 1, Day 2 (SCD2), and Day 3 (Quality Failure) VCF + FOAPAL batches
python data_generator/generate_univ_vcf_data.py

# 2. Configure credentials
Copy-Item .env.example .env
Copy-Item dbt_univ_spend/profiles.yml.example dbt_univ_spend/profiles.yml

# 3. Build dbt + Snowpark/boto3 runner image
docker compose build dbt

# 4. Upload Day 1 to AWS S3 (or 'internal' stage fallback) and trigger COPY INTO
docker compose run --rm -w /workspace dbt python data_generator/upload_and_ingest.py --batch day1 --env DEV --mode s3

# 5. Run dbt pipeline
docker compose run --rm dbt dbt deps
docker compose run --rm dbt dbt seed --target dev
docker compose run --rm dbt dbt source freshness --target dev
docker compose run --rm dbt dbt snapshot --target dev
docker compose run --rm dbt dbt build --target dev
```
