# University Credit Spend Platform — Roadmap & Status

**Goal:** End-to-end 5-year Data Engineer platform ingesting **U.S. Bank VCF 4.0** (`.vcf` tab-delimited `6/7`, `T1`–`T15`) + **CruzFly** (`.ndjson` `VARIANT` + `cruzfly_coa_segments.csv`) via **AWS S3 → Snowflake (`RAW`, Snowpark, Masking, RAP) → dbt Core (`STAGING`, `SNAPSHOTS`, `INTERMEDIATE`, `GOLD`) → Sigma BI → GitHub Actions CI/CD**.
**Last updated:** 2026-12-15
**Timebox:** 7-day AWS Cloud + Snowflake Trial sprint (with Internal Stage fallback after Day 7).

Legend: `✅` done · `🔄` in progress · `⬜` not started · `⏸` deferred

---

## Resources

| Item | Value / Path |
| :--- | :--- |
| Architecture & Schema Spec | `docs/ARCHITECTURE_AND_SCHEMA_SPEC.md` |
| Dual-Output Generator | `data_generator/generate_univ_vcf_data.py` |
| Cloud / Stage Uploader | `data_generator/upload_and_ingest.py` (`--mode s3` or `--mode internal`) |
| Snowflake SQL Scripts | `snowflake/01_*.sql` through `snowflake/05_*.sql` |
| dbt Project | `dbt_univ_spend/` (12 `DIM_*` / `DIM_COA_*`, 2 `FACT_*`, 2 `MART_*`, 1 `VW_*`) |
| Sigma Guide | `sigma/SIGMA_WORKBOOKS_GUIDE.md` |
| CI/CD Workflows | `.github/workflows/ci_pr.yml`, `.github/workflows/cd_prod.yml` |

---

## Phase 0 — Local Workspace, Repo & Dual-Output Data (`Day 1`)
- ✅ Create master specification (`docs/ARCHITECTURE_AND_SCHEMA_SPEC.md`), Docker setup, `.env.example`, `.gitignore`, `.sqlfluff`
- ✅ Implement dual-output generator (`generate_univ_vcf_data.py`) emitting U.S. Bank VCF (`P-Card`, `CTE Card`, `Instant Card` + L1/L2/L3 `T7`, `T9`, `T2`, `T14`/`T15`) + CruzFly NDJSON (incl. FOAPAL splits & ~8% unallocated) + `cruzfly_coa_segments.csv`
- ✅ Verify local generation across `day1`, `day2_scd`, and `day3_quality`
- ⬜ Copy `.env.example` → `.env` and `dbt_univ_spend/profiles.yml.example` → `dbt_univ_spend/profiles.yml`
- ⬜ Build Docker image (`docker compose build dbt`) & initialize Git (`git init -b main`)

## Phase 1 — Snowflake Platform, RBAC & FinOps (`Day 1`)
- ✅ `snowflake/01_rbac_warehouses_finops.sql` written
- ⬜ Run `01_rbac_warehouses_finops.sql` as `ACCOUNTADMIN`; verify `UNIV_TRIAL_MONITOR`, roles, and `INGEST_WH`/`DBT_WH`/`SIGMA_WH`

## Phase 2 — AWS S3 Landing & Snowflake `RAW` (`Day 2` — AWS Priority)
- ✅ `snowflake/02_aws_s3_stage_and_raw_tables.sql` & `upload_and_ingest.py` written
- ⬜ Create AWS S3 bucket + IAM Role, link `S3_VCF_INTEGRATION` (`DESC INTEGRATION`), run `02_*.sql`
- ⬜ Ingest `day1`: `docker compose run --rm -w /workspace dbt python data_generator/upload_and_ingest.py --batch day1 --env DEV --mode s3`

## Phase 3 — Snowpark VCF Parser & Audit Gate (`Day 3`)
- ✅ `snowflake/03_snowpark_vcf_parser_streams_tasks.sql` written (`6/7` Set validation + `T1`–`T15` routing + `DLQ_VCF_QUARANTINE`)
- ⬜ Deploy `03_*.sql` and confirm `CTRL_BATCH_AUDIT` shows `RECONCILIATION_STATUS = 'MATCH'` and `DLQ_VCF_QUARANTINE` = 0 rows

## Phase 4 — dbt Build (`STAGING` → `SNAPSHOTS` → `INTERMEDIATE` → `GOLD`) & SCD2 (`Day 4`)
- ✅ Implemented `stg_usbank_vcf__*`, `stg_cruzfly__*` (`LATERAL FLATTEN`), 8 SCD2 `snap_*` models, `int_spend__*`, 12 `DIM_*` / `DIM_COA_*` dimensions (`DIM_COA_*_SK`), `FACT_CARD_TRANSACTION`, `FACT_CARD_TRANSACTION_DETAIL`, marts, and reconciliation test
- ⬜ Run Day 1 `dbt deps && dbt seed --target dev && dbt source freshness --target dev && dbt snapshot --target dev && dbt build --target dev`
- ⬜ Ingest `day2_scd`, rerun `dbt snapshot` + `dbt build`, and verify SCD2 `VALID_FROM`/`VALID_TO` on `DIM_CARD_ACCOUNT` and `DIM_COA_ORGANIZATION`

## Phase 5 — Governance, Day 3 Quality Gate & Time Travel (`Day 5`)
- ✅ `snowflake/04_governance_masking_rap.sql` & `05_sigma_finops_cloning.sql` written
- ⬜ Apply `04_*.sql` and verify `MP_CARD_PII` / `MP_EMAIL_PII` + `RAP_COLLEGE_ACCESS` under `UNIV_COLLEGE_ANALYST_ROLE` vs. `UNIV_EXEC_ROLE`
- ⬜ Ingest `day3_quality` defect batch: confirm `DLQ_VCF_QUARANTINE` captures `T99` & broken `T5`, `CTRL_BATCH_AUDIT` flags mismatch, and `dbt test --target dev` catches the orphan card & `BAD_FUND_999`
- ⬜ Run `05_*.sql` and verify Time Travel & Zero-Copy Cloning

## Phase 6 — Sigma Computing Live Workbooks (`Day 6`)
- ✅ `sigma/SIGMA_WORKBOOKS_GUIDE.md` written
- ⬜ Connect Sigma (`SIGMA_WH`), build Executive / FOAPAL+Tax / FinOps workbooks, verify live RLS, capture screenshots

## Phase 7 — Git + GitHub Actions CI/CD & Post-AWS Cutover (`Day 7`)
- ✅ `.github/workflows/ci_pr.yml` & `.github/workflows/cd_prod.yml` written
- ⬜ Push to GitHub, add Snowflake Secrets, verify PR Zero-Copy Clone CI and `PROD` CD, then switch `.env` `INGEST_MODE=internal` when AWS trial ends
