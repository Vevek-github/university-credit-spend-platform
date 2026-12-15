# University Credit Spend Platform — Roadmap & Status

**Goal:** Build and verify an end-to-end, 5-year Data Engineer portfolio platform ingesting **U.S. Bank tab-delimited VCF** files + **University FOAPAL** hierarchy via **AWS S3 → Snowflake (`RAW` / Snowpark / Governance) → dbt Core (`STAGING` / `INTERMEDIATE` / `SNAPSHOTS` / `GOLD`) → Sigma BI → GitHub Actions CI/CD**.
**Last updated:** 2026-12-15
**Timebox:** 7-day AWS Cloud + Snowflake Trial sprint (with Internal Stage fallback after Day 7).

Legend: `✅` done · `🔄` in progress · `⬜` not started · `⏸` deferred

---

## Architecture & Component Map

```text
U.S. Bank VCF (HDR, T1–T11, TRL) + University FOAPAL CSV
   │
   ▼  (Days 1–7: AWS S3 External Stage | Post-Day 7: Snowflake Internal Stage)
Snowflake RAW Layer (UNIV_SPEND_<ENV>.RAW)
   ├── VCF_RAW_LINES (Schema-agnostic landing + lineage metadata)
   ├── STR_VCF_RAW_LINES + TSK_PARSE_VCF_STREAM + SP_PARSE_VCF_BATCH (Snowpark Python)
   ├── Typed RAW_T* tables + FOAPAL_HIERARCHY
   └── BATCH_CONTROL_AUDIT (HDR/TRL check) + VCF_QUARANTINE (Dead-Letter)
   │
   ▼  (dbt Core 1.8.8 / dbt-snowflake 1.8.4 on DBT_WH)
dbt Transformation Layers
   ├── STAGING    (stg_* views: type cast, TZ norm, QUALIFY dedup, freshness)
   ├── SNAPSHOTS  (snap_cardholders, snap_accounts: SCD Type 2 history)
   ├── INTERMEDIATE (int_*: VCF + FOAPAL segments, Dept->College->Univ, policy flags)
   └── GOLD       (dim_*, fct_card_spend [incremental merge], fct_daily_balances,
                   mart_college_spend_summary, mart_university_spend_overview)
   │
   ▼  (Snowflake Native Governance: Dynamic Masking + Row Access Policies)
Sigma Computing Workbooks (SIGMA_WH) & GitHub Actions CI/CD (Zero-Copy Clone PRs)
```

## Resources

| Item | Value / Path |
| :--- | :--- |
| Project Root | `university-credit-spend-platform/` |
| Synthetic Generator | `data_generator/generate_univ_vcf_data.py` |
| Cloud / Stage Uploader | `data_generator/upload_and_ingest.py` (`--mode s3` or `--mode internal`) |
| Snowflake SQL Scripts | `snowflake/01_*.sql` through `snowflake/05_*.sql` |
| dbt Project | `dbt_univ_spend/` (`univ_credit_spend` profile) |
| Sigma Guide | `sigma/SIGMA_WORKBOOKS_GUIDE.md` |
| CI/CD Workflows | `.github/workflows/ci_pr.yml`, `.github/workflows/cd_prod.yml` |
| Snowflake DBs & WHs | `UNIV_SPEND_DEV`, `UNIV_SPEND_TEST`, `UNIV_SPEND_PROD` · `INGEST_WH`, `DBT_WH`, `SIGMA_WH` (`X-Small`, 60s auto-suspend) |
| AWS Landing Target | `s3://univ-credit-spend-vcf-landing/usbank/vcf/` |

---

## Phase 0 — Local Workspace, Repo & Synthetic Data (`Day 1`)
- ✅ Create project scaffold (`README.md`, `.env.example`, `.gitignore`, `Dockerfile.dbt`, `docker-compose.yml`, `.sqlfluff`)
- ✅ Implement U.S. Bank VCF + FOAPAL generator (`data_generator/generate_univ_vcf_data.py`)
- ✅ Verify local batch generation:
  - `day1`: 973 VCF records, `$508,016.81` total `T5` spend
  - `day2_scd`: 385 VCF records (6 cardholder/credit-limit SCD2 mutations), `$161,374.55` spend
  - `day3_quality`: 73 VCF records with intentional defects (`T99`, truncated `T5`, orphan card, unmapped FOAPAL, `TRL` mismatch)
- ⬜ Copy `.env.example` → `.env` and `dbt_univ_spend/profiles.yml.example` → `dbt_univ_spend/profiles.yml` with Snowflake Trial & AWS keys
- ⬜ Build Docker runner (`docker compose build dbt`)
- ⬜ Initialize Git (`git init`, create `main` branch, commit scaffold — verify `.env` and `profiles.yml` are gitignored)

---

## Phase 1 — Snowflake Platform, RBAC & FinOps (`Day 1`)
Script: `snowflake/01_rbac_warehouses_finops.sql`
- ✅ Write RBAC, warehouse isolation, resource monitor, and DB/schema provisioning SQL
- ⬜ Execute `01_rbac_warehouses_finops.sql` in Snowsight as `ACCOUNTADMIN`
- ⬜ Verify `UNIV_TRIAL_MONITOR` (50 credit monthly quota, notify @75%, suspend @90%)
- ⬜ Verify roles (`UNIV_LOADER_ROLE`, `UNIV_TRANSFORM_ROLE`, `SIGMA_BI_ROLE`, `UNIV_COLLEGE_ANALYST_ROLE`, `UNIV_EXEC_ROLE`) and `X-Small` warehouses (`INGEST_WH`, `DBT_WH`, `SIGMA_WH`)

---

## Phase 2 — AWS S3 Landing & Snowflake `RAW` Tables (`Day 2` — AWS Priority)
Scripts: `snowflake/02_aws_s3_stage_and_raw_tables.sql`, `data_generator/upload_and_ingest.py`
- ✅ Write S3 Storage Integration, External/Internal Stage, File Formats, and `RAW` DDL
- ✅ Write `boto3` + `snowflake-connector-python` uploader (`upload_and_ingest.py`)
- ⬜ In AWS Console: create S3 bucket `univ-credit-spend-vcf-landing` and IAM Role `snowflake-vcf-s3-role` with S3 read/list permissions
- ⬜ In Snowsight: create `S3_VCF_INTEGRATION`, run `DESC INTEGRATION S3_VCF_INTEGRATION`, and update AWS IAM Role trust policy with `STORAGE_AWS_IAM_USER_ARN` + `STORAGE_AWS_EXTERNAL_ID`
- ⬜ Run `02_aws_s3_stage_and_raw_tables.sql` and confirm `LIST @UNIV_SPEND_DEV.RAW.VCF_S3_STAGE;` succeeds
- ⬜ Ingest `day1` from S3:
  ```powershell
  docker compose run --rm -w /workspace dbt python data_generator/upload_and_ingest.py --batch day1 --env DEV --mode s3
  ```

---

## Phase 3 — Snowpark VCF Application-Code Parser & Audit Gate (`Day 3`)
Script: `snowflake/03_snowpark_vcf_parser_streams_tasks.sql`
- ✅ Write `STR_VCF_RAW_LINES` Stream, `SP_PARSE_VCF_BATCH()` Snowpark Python stored procedure, and `TSK_PARSE_VCF_STREAM` Task
- ⬜ Deploy `03_snowpark_vcf_parser_streams_tasks.sql` in Snowsight
- ⬜ Verify `day1` record counts across `RAW_T6_COMPANY`, `RAW_T10_ORG`, `RAW_T4_CARDHOLDERS`, `RAW_T3_ACCOUNTS`, `RAW_T11_CYCLES`, `RAW_T1_BALANCES`, `RAW_T5_TRANSACTIONS`, `RAW_T7_LINE_ITEMS`
- ⬜ Verify `RAW.VCF_QUARANTINE` = 0 rows and `RAW.BATCH_CONTROL_AUDIT` shows `RECONCILIATION_STATUS = 'MATCH'`

---

## Phase 4 — dbt 4-Layer Build & Day 2 SCD Type 2 Verification (`Day 4`)
Folder: `dbt_univ_spend/`
- ✅ Implement `staging` (`stg_*`), `snapshots` (`snap_cardholders`, `snap_accounts`), `intermediate` (`int_*`), `marts` (`dim_*`, `fct_*`, `mart_*`), `seeds`, and singular reconciliation tests
- ⬜ Run Day 1 dbt verification:
  ```powershell
  docker compose run --rm dbt dbt deps
  docker compose run --rm dbt dbt debug --target dev
  docker compose run --rm dbt dbt seed --target dev
  docker compose run --rm dbt dbt source freshness --target dev
  docker compose run --rm dbt dbt snapshot --target dev
  docker compose run --rm dbt dbt build --target dev
  ```
- ⬜ Ingest `day2_scd` batch (`--batch day2_scd --env DEV --mode s3`) and rerun `dbt snapshot --target dev` + `dbt build --target dev`
- ⬜ Query `UNIV_SPEND_DEV.SNAPSHOTS.SNAP_CARDHOLDERS` & `SNAP_ACCOUNTS` to verify `DBT_VALID_FROM` / `DBT_VALID_TO` SCD Type 2 history rows for the 6 mutated cardholders
- ⬜ Verify `assert_gold_reconciles_raw_t5` passes with `$0.00` variance

---

## Phase 5 — Governance Policies, Day 3 Quality Gate & Time Travel (`Day 5`)
Scripts: `snowflake/04_governance_masking_rap.sql`, `snowflake/05_sigma_finops_cloning.sql`
- ✅ Write Dynamic Data Masking, Row Access Policy, FinOps View, and Cloning SQL
- ⬜ Run `04_governance_masking_rap.sql` in Snowsight
- ⬜ Verify **Governance Split**:
  - `USE ROLE UNIV_COLLEGE_ANALYST_ROLE` → sees masked `EMAIL` (`***@univ.edu`), masked `MASKED_PAN`, and only `COL_ENG` / `COL_SCI` rows in `FCT_CARD_SPEND`
  - `USE ROLE UNIV_EXEC_ROLE` → sees unmasked values and all colleges
- ⬜ Ingest `day3_quality` defect batch (`--batch day3_quality --env DEV --mode s3`) and verify:
  - `RAW.VCF_QUARANTINE` captures the `T99` unknown app code and broken `T5` line
  - `RAW.BATCH_CONTROL_AUDIT` flags `MISMATCH_OR_QUARANTINE`
  - `dbt test --target dev` fails on `relationships` (orphan card) and `assert_no_unmapped_foapal_in_gold` (blocks bad data from clean Gold promotion)
- ⬜ Run `05_sigma_finops_cloning.sql` and verify Time Travel recovery (`AT (OFFSET => -300)`) + Zero-Copy Clone (`UNIV_SPEND_TEST CLONE UNIV_SPEND_PROD`)

---

## Phase 6 — Sigma Computing Live Workbooks (`Day 6` — Before Trial Window Ends)
Guide: `sigma/SIGMA_WORKBOOKS_GUIDE.md`
- ✅ Write Sigma connection & 3-workbook blueprint
- ⬜ Start Sigma 14-day trial and connect to Snowflake (`SIGMA_WH`, `UNIV_SPEND_DEV.GOLD`)
- ⬜ Build **Workbook A:** University Executive Spend Overview (drill `University -> College -> Dept -> FOAPAL -> Merchant -> Txn`)
- ⬜ Build **Workbook B:** College & FOAPAL Budget Utilization + Policy Exceptions
- ⬜ Build **Workbook C:** Pipeline Health, Batch Audit (`BATCH_CONTROL_AUDIT`, `VCF_QUARANTINE`) & FinOps Credit Burn (`VW_FINOPS_WAREHOUSE_CREDITS`)
- ⬜ Test Sigma connection as `UNIV_COLLEGE_ANALYST_ROLE` to verify Snowflake Row Access Policy + Masking apply live in BI
- ⬜ Save screenshots of all 3 workbooks + Snowflake Query Profile + `dbt docs` lineage graph for portfolio/GitHub README

---

## Phase 7 — Git + GitHub Actions CI/CD & Post-AWS Cutover (`Day 7`)
Workflows: `.github/workflows/ci_pr.yml`, `.github/workflows/cd_prod.yml`
- ✅ Write PR Slim CI (Zero-Copy Clone) and CD Prod workflows
- ⬜ Push project to GitHub and configure Repository Secrets (`SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`)
- ⬜ Provision clean `UNIV_SPEND_PROD` database (`02`–`04` SQL + clean `day1` + `day2_scd` load + `dbt build --target prod`)
- ⬜ Open a test feature branch & PR → confirm `ci_pr.yml` creates `UNIV_SPEND_CI_PR_<n>`, runs `dbt build`, and drops the clone
- ⬜ Merge PR to `main` → confirm `cd_prod.yml` deploys to `UNIV_SPEND_PROD` and uploads `dbt-prod-docs` artifacts
- ⬜ **Post-Day 7 AWS Cutover:** Update `.env` `INGEST_MODE=internal` so future runs seamlessly use `@RAW.VCF_INTERNAL_STAGE` after AWS access closes
