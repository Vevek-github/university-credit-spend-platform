# Architecture & Gold Schema Specification

Full specification for the **University Credit Spend Analytics** platform combining **U.S. Bank VCF 4.0** (`.vcf` tab-delimited: `HDR`/`TRL`, `T1`, `T2`, `T3`, `T4`, `T5`, `T6`, `T7`, `T9`, `T10`, `T11`, `T14`, `T15`) and **CruzFly** (`.ndjson` expense allocations + `cruzfly_coa_segments.csv`).

## 1. Source-to-Gold Responsibilities
- **U.S. Bank VCF:** Authoritative cardholder (`T4`), card account (`T3` — `P-Card`, `CTE Card`, `Instant Card`), billing period (`T11`), statement balance (`T1`), transaction & Level 1/2 tax (`T5`), and Level 3 details (`T7` Line Items, `T9` Lodging, `T2` Car Rental, `T14`/`T15` Air Travel).
- **CruzFly NDJSON:** Authoritative expense report workflow (`expense_report_id`, `approval_status`, `approved_by`) and 1-to-many **FOAPAL split allocations** matched to U.S. Bank `T5` via `(ACCOUNT_NUMBER, TRANSACTION_REFERENCE_NUMBER, POSTING_DATE)`. Unmatched `T5` transactions are retained in `FACT_CARD_TRANSACTION` with `IS_UNALLOCATED_IN_CRUZFLY = TRUE` and `-1` COA surrogate keys.
- **CruzFly COA Master CSV:** Master segment definitions and College/Department hierarchy feeding the 6 SCD Type 2 **`DIM_COA_*`** dimensions (`DIM_COA_FUND`, `DIM_COA_ORGANIZATION`, `DIM_COA_ACCOUNT`, `DIM_COA_PROGRAM`, `DIM_COA_ACTIVITY`, `DIM_COA_LOCATION`).

## 2. Naming Conventions
- **Snowflake Objects:** Unquoted `UPPER_SNAKE_CASE` (`UNIV_SPEND_DEV`, `RAW.USBANK_VCF_*`, `RAW.CRUZFLY_*`, `GOLD.DIM_*`, `GOLD.FACT_*`).
- **dbt Models:** `stg_<source>__<entity>` (views), `snap_<entity>` (SCD2 tables), `int_<domain>__<purpose>` (tables), `DIM_*` / `FACT_*` / `MART_*` / `VW_*` (Gold).
- **COA Surrogate Keys:** `DIM_COA_FUND_SK`, `DIM_COA_ORG_SK`, `DIM_COA_ACCT_SK`, `DIM_COA_PROG_SK`, `DIM_COA_ACTV_SK`, `DIM_COA_LOC_SK` — each hashed from `(<CODE>, VALID_FROM, VALID_TO)`.
