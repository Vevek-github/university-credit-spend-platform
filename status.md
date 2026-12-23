# University Credit Spend Platform — Roadmap & Status

**Goal:** End-to-end BI & Data Engineering platform ingesting **U.S. Bank VCF 4.0** (`.vcf` tab-delimited `6/7`, `T1`–`T15`) + **CruzFly** (`.ndjson` `VARIANT` + `cruzfly_coa_segments.csv`) via **AWS S3 → Snowflake (`RAW`, Snowpark Python, Masking, RAP, Dynamic Table, Semantic View) → `dbt` Core (`STAGING`, `SNAPSHOTS`, `INTERMEDIATE`, `GOLD`) → Power BI (DAX, RLS) → GitHub Actions CI/CD**.
**Last updated:** 2026-12-22
**Timebox:** 10-day (1.5-week) sprint to verify all live runs, Power BI dashboards, and CI/CD.

Legend: `✅` done · `🔄` in progress · `⬜` not started · `⏸` deferred

---

## Resources

| Item | Value / Path |
| :--- | :--- |
| Architecture & Schema Spec | `docs/ARCHITECTURE_AND_SCHEMA_SPEC.md` |
| Dual-Output Generator | `data_generator/generate_univ_vcf_data.py` |
| Cloud / Stage Uploader | `data_generator/upload_and_ingest.py` (`--mode s3` or `--mode internal`) |
| Snowflake SQL Scripts | `snowflake/01_*.sql` through `snowflake/06_*.sql` (incl. Dynamic Table + Semantic View) |
| `dbt` Project | `dbt_univ_spend/` (13 `DIM_*` / `DIM_COA_*` incl. `DIM_DATE`, 2 `FACT_*`, 2 `MART_*`, 1 `VW_*`, `exposures.yml`) |
| CI/CD Workflows | `.github/workflows/ci_pr.yml`, `.github/workflows/cd_prod.yml` |
| Resume & BI Playbook | `../../BI developer/UNIVERSITY_SPEND_RESUME_AND_BI_PLAYBOOK.md` |
| Resume Draft | `../../BI developer/BI_ENGINEER_RESUME_DRAFT.md` |
| Power BI ERD & Mockups | `../../BI developer/POWER_BI_ERD_AND_DASHBOARD_MOCKUPS.html` |
| Sigma Guide *(optional)* | `sigma/SIGMA_WORKBOOKS_GUIDE.md` |

---

## Phase 0 — Local Workspace, Repo & Dual-Output Data
- ✅ Create master specification (`docs/ARCHITECTURE_AND_SCHEMA_SPEC.md`), Docker setup, `.env.example`, `.gitignore`, `.sqlfluff`
- ✅ Implement dual-output generator (`generate_univ_vcf_data.py`) emitting U.S. Bank VCF (`P-Card`, `CTE Card`, `Instant Card` + L1/L2/L3 `T7`, `T9`, `T2`, `T14`/`T15`) + CruzFly NDJSON (incl. FOAPAL splits & ~8% unallocated) + `cruzfly_coa_segments.csv`
- ✅ Verify local generation across `day1`, `day2_scd`, `day3_quality`, `backfill`, and `late_data`
- ✅ Copy `.env.example` → `.env` and `dbt_univ_spend/profiles.yml.example` → `dbt_univ_spend/profiles.yml`
- ✅ Build Docker image (`docker compose build dbt`) & initialize Git (`git init -b main`, pushed to remote)

## Phase 1 — Snowflake Platform, RBAC & FinOps
- ✅ `snowflake/01_rbac_warehouses_finops.sql` written & initial run completed
- ✅ Fixed inverted `SIGMA_BI_ROLE` role hierarchy (prevented unintended `UNIV_EXEC_ROLE` inheritance) & added least-privilege `UNIV_CI_ROLE` *(2026-12-22)*
- ⬜ Re-run updated `01_rbac_warehouses_finops.sql` as `ACCOUNTADMIN` in Snowflake

## Phase 2 — AWS S3 Landing & Snowflake `RAW`
- ✅ `snowflake/02_aws_s3_stage_and_raw_tables.sql` & `upload_and_ingest.py` written
- ✅ Create AWS S3 bucket + IAM Role, link `S3_VCF_INTEGRATION` (`DESC INTEGRATION`), run `02_*.sql`
- ✅ Ingest `day1` from S3 into `RAW`

## Phase 3 — Snowpark VCF Parser & Audit Gate
- ✅ `snowflake/03_snowpark_vcf_parser_streams_tasks.sql` written & initial run completed
- ✅ Fixed `TSK_COPY_FROM_S3` table/column typos (`USBANK_VCF_RAW_LINES`, `FILE_ROW_NUMBER`), replaced binary `float` money math with exact `Decimal`, and added `_safe_int()` *(2026-12-22; `py_compile` passed)*
- ⬜ Re-deploy updated `03_*.sql` in Snowflake and re-verify `CTRL_BATCH_AUDIT` = `MATCH` and `DLQ_VCF_QUARANTINE` = 0 rows

## Phase 4 — `dbt` Build (`STAGING` → `SNAPSHOTS` → `INTERMEDIATE` → `GOLD`) & SCD2
- ✅ Implemented `stg_usbank_vcf__*`, `stg_cruzfly__*` (`LATERAL FLATTEN`), 8 SCD2 `snap_*` models, `int_spend__*`, 12 `DIM_*` / `DIM_COA_*`, `FACT_CARD_TRANSACTION`, `FACT_CARD_TRANSACTION_DETAIL`, marts, and reconciliation test
- ✅ Initial Day 1 `dbt deps`, `dbt seed`, `dbt run`, `dbt snapshot`, and `dbt test` (49 tests passed prior to 2026-12-22 updates)
- ✅ Fixed & upgraded Gold layer *(2026-12-22; `dbt parse --target dev` passed, `EXIT=0`)*:
  - Added conformed July–June fiscal calendar `DIM_DATE.sql` + `TRANSACTION_DATE_KEY` / `POSTING_DATE_KEY`
  - Fixed `FACT_CARD_TRANSACTION.sql`: true point-in-time SCD2 joins (with earliest-version fallback), `last_updated_at` watermark for late CruzFly data, and `delete+insert` on `DIM_CARD_TRANSACTION_SK`
  - Fixed `MART_COLLEGE_SPEND_SUMMARY.sql`: Org-Year YTD budget utilization grain + `LEFT JOIN`s
  - Added descriptions/tests in `_marts_models.yml` and 3 data-product exposures in `exposures.yml`
- ⬜ Re-run live: `docker compose run --rm dbt build --select DIM_DATE FACT_CARD_TRANSACTION+ --full-refresh --target dev` and confirm live `dbt` test count (target `65` tests)
- 🔄 Ingest `day2_scd`, `late_data`, and `backfill`; verify SCD2 `VALID_FROM`/`VALID_TO` and confirm late CruzFly rows replace `UNALLOCATED` cleanly with `$0.00` variance

## Phase 5 — Governance, Quality Gate, Dynamic Table & Semantic View
- ✅ `snowflake/04_governance_masking_rap.sql` updated *(2026-12-22)*: switched to `IS_ROLE_IN_SESSION()`, masked raw PAN/email for `UNIV_EXEC_ROLE`, attached `RAP_COLLEGE_ACCESS` to `MART_UNIVERSITY_SPEND_OVERVIEW`
- ✅ `snowflake/06_dynamic_tables_and_semantic_view.sql` written *(2026-12-22)*: `DT_COLLEGE_SPEND_DAILY` (`TARGET_LAG = '1 day'`) + native Semantic View `SV_UNIVERSITY_CARD_SPEND`
- ⬜ Apply `04_*.sql` and verify masking + `RAP_COLLEGE_ACCESS` across `UNIV_COLLEGE_ANALYST_ROLE` vs. `UNIV_EXEC_ROLE`
- ⬜ Ingest `day3_quality` defect batch: confirm `DLQ_VCF_QUARANTINE` captures `T99` & broken `T5`, `CTRL_BATCH_AUDIT` flags mismatch, and `dbt test --target dev` catches orphan card & `BAD_FUND_999`
- ⬜ Run `05_sigma_finops_cloning.sql` and verify Time Travel, Zero-Copy Cloning, and `VW_FINOPS_WAREHOUSE_CREDITS`
- ⬜ Run `06_dynamic_tables_and_semantic_view.sql` and verify `DT_COLLEGE_SPEND_DAILY` refresh + `SELECT * FROM SEMANTIC_VIEW(...)`

## Phase 6 — Power BI Semantic Model, DAX & Dashboards *(Primary BI Layer)*
- ✅ Star Schema ERD, 4-page dashboard mockups, and DAX measures library documented (`POWER_BI_ERD_AND_DASHBOARD_MOCKUPS.html` + `UNIVERSITY_SPEND_RESUME_AND_BI_PLAYBOOK.md`)
- ⬜ Connect Power BI Desktop to Snowflake `GOLD` (plus audit/FinOps views)
- ⬜ Build relationships (`DIM_DATE` marked as Date Table, inactive `POSTING_DATE_KEY`, `DIM_CARD_TRANSACTION` bridge) + DAX measures (`FYTD`, `YoY %`, `MoM %`, `Rolling 12-Month`, `WoW %`, utilization, unallocated aging, tax audit, org budget)
- ⬜ Build 4 dashboard pages, test `College_Analyst` RLS, and capture portfolio screenshots
- ⏸ Optional: Sigma Computing live workbooks (`sigma/SIGMA_WORKBOOKS_GUIDE.md`)

## Phase 7 — Git + GitHub Actions CI/CD & Post-AWS Cutover
- ✅ `.github/workflows/ci_pr.yml` hardened *(2026-12-22; YAML validated)*: removed `|| true` from `sqlfluff`, switched from `ACCOUNTADMIN` to `UNIV_CI_ROLE`, added `dbt source freshness`, added Slim CI `--defer` fallback
- ✅ `.github/workflows/cd_prod.yml` written
- ⬜ Push updates to GitHub, configure Snowflake Secrets (`UNIV_CI_ROLE`), verify green PR Zero-Copy Clone CI and `PROD` CD artifact upload
- ⬜ Switch `.env` `INGEST_MODE=internal` if AWS trial window ends
