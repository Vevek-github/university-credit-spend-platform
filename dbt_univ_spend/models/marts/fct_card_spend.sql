{{
    config(
        materialized='incremental',
        unique_key='txn_id',
        incremental_strategy='merge',
        cluster_by=['posting_date', 'college_code']
    )
}}

SELECT
    txn_id,
    card_token,
    cardholder_id,
    cardholder_type,
    {{ dbt_utils.generate_surrogate_key(['merchant_name', 'mcc_code']) }} AS merchant_sk,
    effective_foapal_key AS foapal_key,
    fund_code,
    org_code,
    dept_name,
    college_code,
    college_name,
    university_name,
    account_code,
    posting_date,
    txn_date,
    billing_amount_usd,
    currency,
    merchant_name,
    mcc_code,
    mcc_category,
    spend_risk_tier,
    line_item_count,
    total_tax_usd,
    is_unmapped_foapal,
    is_split_txn_flag,
    is_weekend_spend,
    is_high_value_txn,
    source_file,
    ingested_at
FROM {{ ref('int_spend_with_foapal') }}
{% if is_incremental() %}
WHERE ingested_at > (SELECT COALESCE(MAX(ingested_at), '1900-01-01'::TIMESTAMP_NTZ) FROM {{ this }})
{% endif %}
