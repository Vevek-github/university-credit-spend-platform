SELECT DISTINCT
    {{ dbt_utils.generate_surrogate_key(['merchant_name', 'mcc_code']) }} AS merchant_sk,
    merchant_name,
    mcc_code,
    mcc_category,
    spend_risk_tier
FROM {{ ref('int_spend_with_foapal') }}
