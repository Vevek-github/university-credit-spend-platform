SELECT
    {{ dbt_utils.generate_surrogate_key(['TRIM(mcc_code::VARCHAR)']) }} AS DIM_MERCHANT_CATEGORY_SK,
    TRIM(mcc_code::VARCHAR) AS MCC_CODE,
    TRIM(merchant_category_nm) AS MERCHANT_CATEGORY_NM,
    UPPER(TRIM(spend_risk_tier)) AS SPEND_RISK_TIER
FROM {{ ref('mcc_category_map') }}
