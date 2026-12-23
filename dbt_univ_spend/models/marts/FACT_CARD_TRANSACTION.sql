{{
    config(
        materialized='incremental',
        unique_key='DIM_CARD_TRANSACTION_SK',
        incremental_strategy='delete+insert',
        cluster_by=['TRANSACTION_DATE', 'COLLEGE_CODE']
    )
}}

-- Uses delete+insert on DIM_CARD_TRANSACTION_SK so late-arriving CruzFly splits
-- (split_seq=1..N) cleanly replace an earlier UNALLOCATED row (split_seq=0)
-- instead of double-counting spend.
-- Point-in-time SCD2 lookups match m.posting_date end-of-day against [VALID_FROM, VALID_TO),
-- falling back to the earliest snapshot version if posting_date precedes the initial load.

WITH m AS (
    SELECT
        *,
        DATEADD('second', 86399, posting_date::TIMESTAMP_NTZ) AS as_of_ts
    FROM {{ ref('int_spend__vcf_cruzfly_matched') }}
    {% if is_incremental() %}
    WHERE last_updated_at > (SELECT COALESCE(MAX(LAST_UPDATED_AT), '1900-01-01'::TIMESTAMP_NTZ) FROM {{ this }})
    {% endif %}
),
acct_dim AS (
    SELECT * FROM {{ ref('DIM_CARD_ACCOUNT') }}
),
acct_first AS (
    SELECT * FROM acct_dim
    QUALIFY ROW_NUMBER() OVER (PARTITION BY CARD_NUMBER ORDER BY VALID_FROM ASC) = 1
),
supp_dim AS (
    SELECT * FROM {{ ref('DIM_SUPPLIER') }}
),
supp_first AS (
    SELECT * FROM supp_dim
    QUALIFY ROW_NUMBER() OVER (PARTITION BY SUPPLIER_NM ORDER BY VALID_FROM ASC) = 1
),
fund_dim AS (
    SELECT * FROM {{ ref('DIM_COA_FUND') }}
),
fund_first AS (
    SELECT * FROM fund_dim
    QUALIFY ROW_NUMBER() OVER (PARTITION BY FUND_CODE ORDER BY VALID_FROM ASC) = 1
),
org_dim AS (
    SELECT * FROM {{ ref('DIM_COA_ORGANIZATION') }}
),
org_first AS (
    SELECT * FROM org_dim
    QUALIFY ROW_NUMBER() OVER (PARTITION BY ORGANIZATION_CODE ORDER BY VALID_FROM ASC) = 1
),
coa_acct_dim AS (
    SELECT * FROM {{ ref('DIM_COA_ACCOUNT') }}
),
coa_acct_first AS (
    SELECT * FROM coa_acct_dim
    QUALIFY ROW_NUMBER() OVER (PARTITION BY ACCOUNT_CODE ORDER BY VALID_FROM ASC) = 1
),
prog_dim AS (
    SELECT * FROM {{ ref('DIM_COA_PROGRAM') }}
),
prog_first AS (
    SELECT * FROM prog_dim
    QUALIFY ROW_NUMBER() OVER (PARTITION BY PROGRAM_CODE ORDER BY VALID_FROM ASC) = 1
),
actv_dim AS (
    SELECT * FROM {{ ref('DIM_COA_ACTIVITY') }}
),
actv_first AS (
    SELECT * FROM actv_dim
    QUALIFY ROW_NUMBER() OVER (PARTITION BY ACTIVITY_CODE ORDER BY VALID_FROM ASC) = 1
),
loc_dim AS (
    SELECT * FROM {{ ref('DIM_COA_LOCATION') }}
),
loc_first AS (
    SELECT * FROM loc_dim
    QUALIFY ROW_NUMBER() OVER (PARTITION BY LOCATION_CODE ORDER BY VALID_FROM ASC) = 1
)

SELECT
    {{ dbt_utils.generate_surrogate_key(['m.dim_card_transaction_sk', 'm.split_seq::VARCHAR']) }} AS FACT_CARD_TRANSACTION_SK,
    m.dim_card_transaction_sk AS DIM_CARD_TRANSACTION_SK,
    bp.BILLING_PERIOD_SK AS DIM_BILLING_PERIOD_SK,
    COALESCE(acc_pit.CARD_ACCOUNT_SK, acc_first.CARD_ACCOUNT_SK) AS DIM_CARD_ACCOUNT_SK,
    COALESCE(sup_pit.DIM_SUPPLIER_SK, sup_first.DIM_SUPPLIER_SK) AS DIM_SUPPLIER_SK,
    mc.DIM_MERCHANT_CATEGORY_SK AS DIM_MERCHANT_CATEGORY_SK,
    COALESCE(fnd_pit.DIM_COA_FUND_SK, fnd_first.DIM_COA_FUND_SK, '-1') AS DIM_COA_FUND_SK,
    COALESCE(org_pit.DIM_COA_ORG_SK, org_first.DIM_COA_ORG_SK, '-1') AS DIM_COA_ORG_SK,
    COALESCE(coa_acct_pit.DIM_COA_ACCT_SK, coa_acct_first.DIM_COA_ACCT_SK, '-1') AS DIM_COA_ACCT_SK,
    COALESCE(prg_pit.DIM_COA_PROG_SK, prg_first.DIM_COA_PROG_SK, '-1') AS DIM_COA_PROG_SK,
    COALESCE(actv_pit.DIM_COA_ACTV_SK, actv_first.DIM_COA_ACTV_SK, '-1') AS DIM_COA_ACTV_SK,
    COALESCE(loc_pit.DIM_COA_LOC_SK, loc_first.DIM_COA_LOC_SK, '-1') AS DIM_COA_LOC_SK,
    COALESCE(
        NULLIF(COALESCE(org_pit.COLLEGE_CODE, org_first.COLLEGE_CODE), 'UNALLOCATED'),
        fb_org_pit.COLLEGE_CODE,
        fb_org_first.COLLEGE_CODE,
        'UNALLOCATED'
    ) AS COLLEGE_CODE,
    m.transaction_date AS TRANSACTION_DATE,
    m.posting_date AS POSTING_DATE,
    TO_NUMBER(TO_CHAR(m.transaction_date, 'YYYYMMDD')) AS TRANSACTION_DATE_KEY,
    TO_NUMBER(TO_CHAR(m.posting_date, 'YYYYMMDD')) AS POSTING_DATE_KEY,
    m.source_amount AS SOURCE_AMOUNT,
    m.source_currency AS SOURCE_CURRENCY,
    m.billing_amount AS BILLING_AMOUNT,
    m.currency_code AS CURRENCY_CODE,
    m.tax_amount AS TAX_AMOUNT,
    m.tax_type AS TAX_TYPE,
    m.allocation_status AS ALLOCATION_STATUS,
    m.is_unallocated_in_cruzfly AS IS_UNALLOCATED_IN_CRUZFLY,
    m.expense_report_id AS EXPENSE_REPORT_ID,
    m.approval_status AS APPROVAL_STATUS,
    m.approved_by AS APPROVED_BY,
    m.enhanced_data_type AS ENHANCED_DATA_TYPE,
    m.is_split_txn_flag AS IS_SPLIT_TXN_FLAG,
    m.is_weekend_spend AS IS_WEEKEND_SPEND,
    m.is_high_value_txn AS IS_HIGH_VALUE_TXN,
    m.ingested_at AS INGESTED_AT,
    m.last_updated_at AS LAST_UPDATED_AT
FROM m
LEFT JOIN acct_dim acc_pit
    ON m.account_number = acc_pit.CARD_NUMBER
    AND m.as_of_ts >= acc_pit.VALID_FROM
    AND m.as_of_ts < COALESCE(acc_pit.VALID_TO, '9999-12-31 23:59:59'::TIMESTAMP_NTZ)
LEFT JOIN acct_first acc_first
    ON m.account_number = acc_first.CARD_NUMBER
LEFT JOIN {{ ref('DIM_BILLING_PERIOD') }} bp
    ON m.source_file = bp.FILE_NAME
    AND COALESCE(acc_pit.CARD_TYPE_NM, acc_first.CARD_TYPE_NM) = bp.CARD_TYPE_NM
LEFT JOIN supp_dim sup_pit
    ON m.supplier_nm = sup_pit.SUPPLIER_NM
    AND m.as_of_ts >= sup_pit.VALID_FROM
    AND m.as_of_ts < COALESCE(sup_pit.VALID_TO, '9999-12-31 23:59:59'::TIMESTAMP_NTZ)
LEFT JOIN supp_first sup_first
    ON m.supplier_nm = sup_first.SUPPLIER_NM
LEFT JOIN {{ ref('DIM_MERCHANT_CATEGORY') }} mc
    ON m.mcc_code = mc.MCC_CODE
LEFT JOIN fund_dim fnd_pit
    ON m.fund_code = fnd_pit.FUND_CODE
    AND m.as_of_ts >= fnd_pit.VALID_FROM
    AND m.as_of_ts < COALESCE(fnd_pit.VALID_TO, '9999-12-31 23:59:59'::TIMESTAMP_NTZ)
LEFT JOIN fund_first fnd_first
    ON m.fund_code = fnd_first.FUND_CODE
LEFT JOIN org_dim org_pit
    ON m.organization_code = org_pit.ORGANIZATION_CODE
    AND m.as_of_ts >= org_pit.VALID_FROM
    AND m.as_of_ts < COALESCE(org_pit.VALID_TO, '9999-12-31 23:59:59'::TIMESTAMP_NTZ)
LEFT JOIN org_first org_first
    ON m.organization_code = org_first.ORGANIZATION_CODE
LEFT JOIN org_dim fb_org_pit
    ON COALESCE(acc_pit.DEFAULT_ORG_CODE, acc_first.DEFAULT_ORG_CODE) = fb_org_pit.ORGANIZATION_CODE
    AND m.as_of_ts >= fb_org_pit.VALID_FROM
    AND m.as_of_ts < COALESCE(fb_org_pit.VALID_TO, '9999-12-31 23:59:59'::TIMESTAMP_NTZ)
LEFT JOIN org_first fb_org_first
    ON COALESCE(acc_pit.DEFAULT_ORG_CODE, acc_first.DEFAULT_ORG_CODE) = fb_org_first.ORGANIZATION_CODE
LEFT JOIN coa_acct_dim coa_acct_pit
    ON m.account_code = coa_acct_pit.ACCOUNT_CODE
    AND m.as_of_ts >= coa_acct_pit.VALID_FROM
    AND m.as_of_ts < COALESCE(coa_acct_pit.VALID_TO, '9999-12-31 23:59:59'::TIMESTAMP_NTZ)
LEFT JOIN coa_acct_first coa_acct_first
    ON m.account_code = coa_acct_first.ACCOUNT_CODE
LEFT JOIN prog_dim prg_pit
    ON m.program_code = prg_pit.PROGRAM_CODE
    AND m.as_of_ts >= prg_pit.VALID_FROM
    AND m.as_of_ts < COALESCE(prg_pit.VALID_TO, '9999-12-31 23:59:59'::TIMESTAMP_NTZ)
LEFT JOIN prog_first prg_first
    ON m.program_code = prg_first.PROGRAM_CODE
LEFT JOIN actv_dim actv_pit
    ON m.activity_code = actv_pit.ACTIVITY_CODE
    AND m.as_of_ts >= actv_pit.VALID_FROM
    AND m.as_of_ts < COALESCE(actv_pit.VALID_TO, '9999-12-31 23:59:59'::TIMESTAMP_NTZ)
LEFT JOIN actv_first actv_first
    ON m.activity_code = actv_first.ACTIVITY_CODE
LEFT JOIN loc_dim loc_pit
    ON m.location_code = loc_pit.LOCATION_CODE
    AND m.as_of_ts >= loc_pit.VALID_FROM
    AND m.as_of_ts < COALESCE(loc_pit.VALID_TO, '9999-12-31 23:59:59'::TIMESTAMP_NTZ)
LEFT JOIN loc_first loc_first
    ON m.location_code = loc_first.LOCATION_CODE
