# Sigma Computing BI Layer Guide (Snowflake Live Connection)

Connect **Sigma Computing** (14-day free trial / Snowflake Partner Connect) directly to your Snowflake `UNIV_SPEND_DEV` (or `UNIV_SPEND_PROD`) `GOLD` schema using `SIGMA_WH` (`X-Small`, 60s auto-suspend).

---

## 1. Snowflake Connection Settings in Sigma
- **Account:** `<SNOWFLAKE_ACCOUNT>`
- **Warehouse:** `SIGMA_WH`
- **Role:**
  - Use `UNIV_EXEC_ROLE` for the University Provost/CFO executive workbook (sees all colleges + unmasked totals).
  - Use `UNIV_COLLEGE_ANALYST_ROLE` to demonstrate **Snowflake Row Access Policies** (`COL_ENG` and `COL_SCI` only) and **Dynamic Data Masking** (`***@univ.edu` & `****-****-****-4001`) enforced automatically in Sigma without duplicating BI logic!

---

## 2. Recommended Workbooks (3 Portfolio Tabs)

### Workbook A: University Executive Credit Spend Overview
- **Source Tables:** `GOLD.MART_UNIVERSITY_SPEND_OVERVIEW`, `GOLD.FCT_CARD_SPEND`, `GOLD.DIM_DATE`
- **KPIs:** Total Campus Spend USD, Active Cardholders, Average Transaction Size, Policy Exception Count, Share of University Spend %.
- **Interactive Drill Path:**
  `University Overview -> College (COL_ENG / COL_SCI / COL_BUS / COL_MED) -> Department -> FOAPAL Fund/Account -> Merchant -> Individual Transaction (T5)`

### Workbook B: College & FOAPAL Budget Utilization
- **Source Tables:** `GOLD.MART_COLLEGE_SPEND_SUMMARY`, `GOLD.FCT_DAILY_BALANCES`, `GOLD.DIM_FOAPAL_ORG`
- **Visuals:**
  - Stacked bar chart: Spend by **Fund** (`STATE_100`, `GRANT_210`, `ENDOW_310`, `AUX_400`) vs. `ANNUAL_BUDGET_USD`.
  - Utilization table: `FCT_DAILY_BALANCES` showing `ENDING_BALANCE_USD` vs. `CREDIT_LIMIT_USD` (`UTILIZATION_PCT`).
  - Exception Queue: Filtered view of `IS_SPLIT_TXN_FLAG`, `IS_WEEKEND_SPEND`, and `IS_HIGH_VALUE_TXN` rows for Dean/Procurement review.

### Workbook C: Pipeline Health, Audit & FinOps Monitor
- **Source Tables:** `RAW.BATCH_CONTROL_AUDIT`, `RAW.VCF_QUARANTINE`, `GOLD.VW_FINOPS_WAREHOUSE_CREDITS`
- **Visuals:**
  - Batch Reconciliation Table: `EXPECTED_DATA_RECORDS` vs. `PARSED_DATA_RECORDS`, `REPORTED_T5_SPEND_USD` vs. `COMPUTED_T5_SPEND_USD`, `RECONCILIATION_STATUS`.
  - Quarantine Log: Displays Day 3 `T99` unknown code & truncated `T5` rows caught before reaching `GOLD`.
  - Credit Burn Chart: Hourly credits across `INGEST_WH`, `DBT_WH`, and `SIGMA_WH`.
