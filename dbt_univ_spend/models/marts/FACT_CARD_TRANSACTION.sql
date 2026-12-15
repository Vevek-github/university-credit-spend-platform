{{
    config(
        materialized='incremental',
        unique_key='FACT_CARD_TRANSACTION_SK',
        incremental_strategy='merge',
        cluster_by=['TRANSACTION_DATE', 'COLLEGE_CODE']
    )
}}

WITH m AS (
    SELECT * FROM {{ ref('int_spend__vcf_cruzfly_matched') }}
    {% if is_incremental() %}
    WHERE ingested_at > (SELECT COALESCE(MAX(INGESTED_AT), '1900-01-01'::TIMESTAMP_NTZ) FROM {{ this }})
    {% endif %}
),
active_acct AS (
    SELECT * FROM {{ ref('DIM_CARD_ACCOUNT') }} WHERE VALID_TO IS NULL
),
active_supp AS (
    SELECT * FROM {{ ref('DIM_SUPPLIER') }} WHERE VALID_TO IS NULL
),
active_fund AS (
    SELECT * FROM {{ ref('DIM_COA_FUND') }} WHERE VALID_TO IS NULL
),
active_org AS (
    SELECT * FROM {{ ref('DIM_COA_ORGANIZATION') }} WHERE VALID_TO IS NULL
),
active_acct_coa AS (
    SELECT * FROM {{ ref('DIM_COA_ACCOUNT') }} WHERE VALID_TO IS NULL
),
active_prog AS (
    SELECT * FROM {{ ref('DIM_COA_PROGRAM') }} WHERE VALID_TO IS NULL
),
active_actv AS (
    SELECT * FROM {{ ref('DIM_COA_ACTIVITY') }} WHERE VALID_TO IS NULL
),
active_loc AS (
    SELECT * FROM {{ ref('DIM_COA_LOCATION') }} WHERE VALID_TO IS NULL
)

SELECT
    {{ dbt_utils.generate_surrogate_key(['m.dim_card_transaction_sk', 'm.split_seq::VARCHAR']) }} AS FACT_CARD_TRANSACTION_SK,
    m.dim_card_transaction_sk AS DIM_CARD_TRANSACTION_SK,
    bp.BILLING_PERIOD_SK AS DIM_BILLING_PERIOD_SK,
    acc.CARD_ACCOUNT_SK AS DIM_CARD_ACCOUNT_SK,
    sup.DIM_SUPPLIER_SK AS DIM_SUPPLIER_SK,
    mc.DIM_MERCHANT_CATEGORY_SK AS DIM_MERCHANT_CATEGORY_SK,
    fnd.DIM_COA_FUND_SK,
    org.DIM_COA_ORG_SK,
    coa_acct.DIM_COA_ACCT_SK,
    prg.DIM_COA_PROG_SK,
    actv.DIM_COA_ACTV_SK,
    loc.DIM_COA_LOC_SK,
    COALESCE(NULLIF(org.COLLEGE_CODE, 'UNALLOCATED'), fallback_org.COLLEGE_CODE, 'UNALLOCATED') AS COLLEGE_CODE,
    m.transaction_date AS TRANSACTION_DATE,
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
    m.ingested_at AS INGESTED_AT
FROM m
LEFT JOIN active_acct acc
    ON m.account_number = acc.CARD_NUMBER
LEFT JOIN {{ ref('DIM_BILLING_PERIOD') }} bp
    ON m.source_file = bp.FILE_NAME
    AND acc.CARD_TYPE_NM = bp.CARD_TYPE_NM
LEFT JOIN active_supp sup
    ON m.supplier_nm = sup.SUPPLIER_NM
LEFT JOIN {{ ref('DIM_MERCHANT_CATEGORY') }} mc
    ON m.mcc_code = mc.MCC_CODE
LEFT JOIN active_fund fnd
    ON m.fund_code = fnd.FUND_CODE
LEFT JOIN active_org org
    ON m.organization_code = org.ORGANIZATION_CODE
LEFT JOIN active_org fallback_org
    ON acc.DEFAULT_ORG_CODE = fallback_org.ORGANIZATION_CODE
LEFT JOIN active_acct_coa coa_acct
    ON m.account_code = coa_acct.ACCOUNT_CODE
LEFT JOIN active_prog prg
    ON m.program_code = prg.PROGRAM_CODE
LEFT JOIN active_actv actv
    ON m.activity_code = actv.ACTIVITY_CODE
LEFT JOIN active_loc loc
    ON m.location_code = loc.LOCATION_CODE
