SELECT
    TRIM(CARD_TOKEN) AS card_token,
    TRIM(CARDHOLDER_ID) AS cardholder_id,
    TRIM(MASKED_PAN) AS masked_pan,
    UPPER(TRIM(CARD_STATUS)) AS card_status,
    CREDIT_LIMIT_USD::NUMBER(18, 2) AS credit_limit_usd,
    UPPER(TRIM(FOAPAL_KEY)) AS foapal_key,
    SOURCE_UPDATED_AT AS source_updated_at,
    SOURCE_FILE AS source_file,
    INGESTED_AT AS ingested_at
FROM {{ source('usbank_vcf_raw', 'RAW_T3_ACCOUNTS') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(CARD_TOKEN)
    ORDER BY SOURCE_UPDATED_AT DESC, INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
