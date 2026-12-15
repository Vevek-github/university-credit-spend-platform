{{
    config(
        materialized='incremental',
        unique_key='balance_sk',
        incremental_strategy='merge'
    )
}}

SELECT
    balance_sk,
    card_token,
    cardholder_id,
    cycle_id,
    as_of_date,
    prev_balance_usd,
    payment_amount_usd,
    ending_balance_usd,
    credit_limit_usd,
    utilization_pct,
    foapal_key,
    org_code,
    dept_name,
    college_code,
    college_name,
    university_name,
    ingested_at
FROM {{ ref('int_account_balances_enriched') }}
{% if is_incremental() %}
WHERE ingested_at > (SELECT COALESCE(MAX(ingested_at), '1900-01-01'::TIMESTAMP_NTZ) FROM {{ this }})
{% endif %}
