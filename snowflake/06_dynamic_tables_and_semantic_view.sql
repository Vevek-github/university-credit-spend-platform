-- ============================================================================
-- 06_dynamic_tables_and_semantic_view.sql
-- High-ROI Snowflake Data Product Layer:
--   1) Declarative Dynamic Table (DT_COLLEGE_SPEND_DAILY) with 1-day lag
--      (matches daily batch cadence to avoid wasted warehouse credits)
--   2) Native Snowflake Semantic View (SV_UNIVERSITY_CARD_SPEND) for
--      governed self-serve SQL & AI / Cortex Analyst readiness
-- Run AFTER: dbt build --select FACT_CARD_TRANSACTION+ --full-refresh
--              and 04_governance_masking_rap.sql
-- ============================================================================

USE ROLE ACCOUNTADMIN;
USE DATABASE UNIV_SPEND_DEV;
USE SCHEMA GOLD;
USE WAREHOUSE DBT_WH;

-- ----------------------------------------------------------------------------
-- 1. Snowflake Dynamic Table: Near-Real-Time Daily College Spend Data Product
-- ----------------------------------------------------------------------------
CREATE OR REPLACE DYNAMIC TABLE UNIV_SPEND_DEV.GOLD.DT_COLLEGE_SPEND_DAILY
  TARGET_LAG = '1 day'
  WAREHOUSE = DBT_WH
  COMMENT = 'Declarative Dynamic Table aggregating daily card spend by fiscal period and college/department (1-day lag matched to daily batch).'
AS
SELECT
    d.FULL_DATE AS SPEND_DATE,
    d.FISCAL_YEAR,
    d.FISCAL_YEAR_LABEL,
    d.FISCAL_QUARTER_LABEL,
    d.FISCAL_PERIOD,
    f.COLLEGE_CODE,
    COALESCE(org.COLLEGE_NAME, 'Unallocated') AS COLLEGE_NAME,
    COALESCE(org.DEPT_NAME, 'Unallocated') AS DEPT_NAME,
    COUNT(DISTINCT f.DIM_CARD_TRANSACTION_SK) AS TXN_COUNT,
    COUNT(DISTINCT f.DIM_CARD_ACCOUNT_SK) AS ACTIVE_CARDS,
    ROUND(SUM(f.BILLING_AMOUNT), 2) AS TOTAL_SPEND_USD,
    ROUND(SUM(CASE WHEN f.IS_UNALLOCATED_IN_CRUZFLY THEN f.BILLING_AMOUNT ELSE 0 END), 2) AS UNALLOCATED_SPEND_USD,
    ROUND(SUM(f.TAX_AMOUNT), 2) AS TOTAL_TAX_USD,
    SUM(CASE WHEN f.IS_SPLIT_TXN_FLAG OR f.IS_WEEKEND_SPEND OR f.IS_HIGH_VALUE_TXN THEN 1 ELSE 0 END) AS POLICY_EXCEPTION_COUNT
FROM UNIV_SPEND_DEV.GOLD.FACT_CARD_TRANSACTION f
LEFT JOIN UNIV_SPEND_DEV.GOLD.DIM_DATE d
    ON f.TRANSACTION_DATE_KEY = d.DATE_KEY
LEFT JOIN UNIV_SPEND_DEV.GOLD.DIM_COA_ORGANIZATION org
    ON f.DIM_COA_ORG_SK = org.DIM_COA_ORG_SK
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8;

-- Note: If your Snowflake edition restricts attaching a RAP directly onto a
-- Dynamic Table referencing a policy-protected base table, remove the line
-- below and rely on the base table policy inheritance / secure view wrapper.
-- ALTER DYNAMIC TABLE UNIV_SPEND_DEV.GOLD.DT_COLLEGE_SPEND_DAILY
--   ADD ROW ACCESS POLICY UNIV_SPEND_DEV.GOVERNANCE.RAP_COLLEGE_ACCESS ON (COLLEGE_CODE);

-- ----------------------------------------------------------------------------
-- 2. Native Snowflake Semantic View: Self-Serve BI & AI / Cortex Ready
--    Follows the 5 building blocks: TABLES, RELATIONSHIPS, FACTS, DIMENSIONS, METRICS
--    Note: A Semantic View is metadata only (zero data copy). Consumers only need
--    SELECT on the Semantic View itself — NOT on the underlying Gold tables.
-- ----------------------------------------------------------------------------
CREATE OR REPLACE SEMANTIC VIEW UNIV_SPEND_DEV.GOLD.SV_UNIVERSITY_CARD_SPEND
  TABLES (
    txns AS UNIV_SPEND_DEV.GOLD.FACT_CARD_TRANSACTION
      PRIMARY KEY (FACT_CARD_TRANSACTION_SK)
      COMMENT = 'Card transaction splits combining U.S. Bank VCF T5 swipes with CruzFly FOAPAL allocations.',

    dim_date AS UNIV_SPEND_DEV.GOLD.DIM_DATE
      PRIMARY KEY (DATE_KEY)
      COMMENT = 'Conformed calendar and July-June university fiscal date dimension.',

    dim_card AS UNIV_SPEND_DEV.GOLD.DIM_CARD_ACCOUNT
      PRIMARY KEY (CARD_ACCOUNT_SK)
      COMMENT = 'SCD Type 2 card account and cardholder dimension (P-Card, CTE Card, Instant Card).',

    dim_org AS UNIV_SPEND_DEV.GOLD.DIM_COA_ORGANIZATION
      PRIMARY KEY (DIM_COA_ORG_SK)
      COMMENT = 'SCD Type 2 College and Department hierarchy with annual org budgets.',

    dim_fund AS UNIV_SPEND_DEV.GOLD.DIM_COA_FUND
      PRIMARY KEY (DIM_COA_FUND_SK),

    dim_acct AS UNIV_SPEND_DEV.GOLD.DIM_COA_ACCOUNT
      PRIMARY KEY (DIM_COA_ACCT_SK),

    dim_supplier AS UNIV_SPEND_DEV.GOLD.DIM_SUPPLIER
      PRIMARY KEY (DIM_SUPPLIER_SK),

    dim_mcc AS UNIV_SPEND_DEV.GOLD.DIM_MERCHANT_CATEGORY
      PRIMARY KEY (DIM_MERCHANT_CATEGORY_SK)
  )

  RELATIONSHIPS (
    txns (TRANSACTION_DATE_KEY) REFERENCES dim_date,
    txns (DIM_CARD_ACCOUNT_SK) REFERENCES dim_card,
    txns (DIM_COA_ORG_SK) REFERENCES dim_org,
    txns (DIM_COA_FUND_SK) REFERENCES dim_fund,
    txns (DIM_COA_ACCT_SK) REFERENCES dim_acct,
    txns (DIM_SUPPLIER_SK) REFERENCES dim_supplier,
    txns (DIM_MERCHANT_CATEGORY_SK) REFERENCES dim_mcc
  )

  FACTS (
    txns.billing_amount AS BILLING_AMOUNT,
    txns.tax_amount AS TAX_AMOUNT,
    txns.unallocated_amount AS CASE WHEN IS_UNALLOCATED_IN_CRUZFLY THEN BILLING_AMOUNT ELSE 0 END,
    txns.policy_exception_flag AS CASE WHEN IS_SPLIT_TXN_FLAG OR IS_WEEKEND_SPEND OR IS_HIGH_VALUE_TXN THEN 1 ELSE 0 END
  )

  DIMENSIONS (
    dim_date.transaction_date AS FULL_DATE,
    dim_date.fiscal_year_label AS FISCAL_YEAR_LABEL,
    dim_date.fiscal_quarter_label AS FISCAL_QUARTER_LABEL,
    dim_date.fiscal_period AS FISCAL_PERIOD,
    txns.college_code AS COLLEGE_CODE,
    dim_org.college_name AS COLLEGE_NAME,
    dim_org.dept_name AS DEPT_NAME,
    dim_org.organization_code AS ORGANIZATION_CODE,
    dim_fund.fund_code AS FUND_CODE,
    dim_fund.fund_desc AS FUND_DESC,
    dim_acct.account_code AS ACCOUNT_CODE,
    dim_acct.account_desc AS ACCOUNT_DESC,
    dim_card.card_type_nm AS CARD_TYPE_NM,
    dim_card.is_virtual_card AS IS_VIRTUAL_CARD,
    dim_supplier.supplier_nm AS SUPPLIER_NM,
    dim_mcc.merchant_category_nm AS MERCHANT_CATEGORY_NM,
    dim_mcc.spend_risk_tier AS SPEND_RISK_TIER,
    txns.allocation_status AS ALLOCATION_STATUS,
    txns.approval_status AS APPROVAL_STATUS,
    txns.enhanced_data_type AS ENHANCED_DATA_TYPE
  )

  METRICS (
    txns.total_spend_usd AS SUM(txns.billing_amount),
    txns.total_tax_usd AS SUM(txns.tax_amount),
    txns.unallocated_spend_usd AS SUM(txns.unallocated_amount),
    txns.transaction_count AS COUNT(DISTINCT txns.DIM_CARD_TRANSACTION_SK),
    txns.active_card_count AS COUNT(DISTINCT txns.DIM_CARD_ACCOUNT_SK),
    txns.avg_transaction_usd AS AVG(txns.billing_amount),
    txns.policy_exception_count AS SUM(txns.policy_exception_flag),
    txns.unallocated_spend_pct AS ROUND(DIV0(SUM(txns.unallocated_amount), SUM(txns.billing_amount)) * 100, 2)
  );

-- ----------------------------------------------------------------------------
-- 3. Role Grants (BI & Self-Serve Consumers)
--    Self-serve / AI consumers only need SELECT on SV_UNIVERSITY_CARD_SPEND.
-- ----------------------------------------------------------------------------
GRANT SELECT ON DYNAMIC TABLE UNIV_SPEND_DEV.GOLD.DT_COLLEGE_SPEND_DAILY TO ROLE SIGMA_BI_ROLE;
GRANT SELECT ON DYNAMIC TABLE UNIV_SPEND_DEV.GOLD.DT_COLLEGE_SPEND_DAILY TO ROLE UNIV_COLLEGE_ANALYST_ROLE;
GRANT SELECT ON DYNAMIC TABLE UNIV_SPEND_DEV.GOLD.DT_COLLEGE_SPEND_DAILY TO ROLE UNIV_EXEC_ROLE;

GRANT SELECT ON SEMANTIC VIEW UNIV_SPEND_DEV.GOLD.SV_UNIVERSITY_CARD_SPEND TO ROLE SIGMA_BI_ROLE;
GRANT SELECT ON SEMANTIC VIEW UNIV_SPEND_DEV.GOLD.SV_UNIVERSITY_CARD_SPEND TO ROLE UNIV_COLLEGE_ANALYST_ROLE;
GRANT SELECT ON SEMANTIC VIEW UNIV_SPEND_DEV.GOLD.SV_UNIVERSITY_CARD_SPEND TO ROLE UNIV_EXEC_ROLE;

-- Example verification query (Step 4 — no joins, no formulas!):
-- SELECT *
-- FROM SEMANTIC_VIEW(
--     UNIV_SPEND_DEV.GOLD.SV_UNIVERSITY_CARD_SPEND
--     DIMENSIONS dim_date.fiscal_quarter_label, dim_org.college_name, dim_card.card_type_nm
--     METRICS txns.total_spend_usd, txns.unallocated_spend_usd, txns.unallocated_spend_pct, txns.transaction_count
--     WHERE dim_card.card_type_nm = 'P-Card'
--       AND dim_mcc.spend_risk_tier = 'HIGH'
-- );
