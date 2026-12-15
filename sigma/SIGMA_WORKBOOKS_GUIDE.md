# Sigma Computing BI Layer Guide (Snowflake Live Connection)

Connect **Sigma Computing** (14-day free trial) directly to `UNIV_SPEND_DEV` (or `UNIV_SPEND_PROD`) `GOLD` schema using `SIGMA_WH` (`X-Small`, 60s auto-suspend).

## 1. Roles to Test Live Governance in Sigma
- **`UNIV_EXEC_ROLE`:** Provost/CFO view — sees all colleges and unmasked cardholder PII.
- **`UNIV_COLLEGE_ANALYST_ROLE`:** Dean/College view — Snowflake automatically masks `CARD_NUMBER` / `EMAIL` (`MP_CARD_PII` / `MP_EMAIL_PII`) and filters rows via `RAP_COLLEGE_ACCESS` (`COL_ENG` & `COL_SCI`).

## 2. Three Portfolio Workbooks
1. **Workbook A — University Executive Spend (`GOLD.MART_UNIVERSITY_SPEND_OVERVIEW`, `GOLD.FACT_CARD_TRANSACTION`, `GOLD.FACT_CARD_TRANSACTION_DETAIL`):**
   - Total Spend, Unallocated in CruzFly Spend (`IS_UNALLOCATED_IN_CRUZFLY = TRUE`), Spend by Card Type (`P-Card`, `CTE Card`, `Instant Card`), and drill-down: `College -> Dept -> FOAPAL -> Supplier -> Swipe -> Level 2/3 Detail (T7/T9/T2/T14/T15)`.
2. **Workbook B — College FOAPAL Budget & Tax Audit (`GOLD.MART_COLLEGE_SPEND_SUMMARY`, `GOLD.DIM_COA_*`, `GOLD.VW_ALL_TAX_DETAILS`):**
   - Budget utilization by Fund/Org/Account + Tax Breakdown by `TAX_LEVEL` (`TRANSACTION`, `LINE_ITEM`, `LODGING`, `CAR_RENTAL`, `ITINERARY_LEG`) and `TAX_TYPE`.
3. **Workbook C — Pipeline Health & FinOps (`RAW.CTRL_BATCH_AUDIT`, `RAW.DLQ_VCF_QUARANTINE`, `GOLD.VW_FINOPS_WAREHOUSE_CREDITS`):**
   - Batch control reconciliation, Day-3 quarantine capture (`T99` & broken `T5`), and hourly warehouse credit metering.
