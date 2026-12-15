SELECT
    TRIM(TXN_ID) AS txn_id,
    TRIM(CARD_TOKEN) AS card_token,
    POSTING_DATE::DATE AS posting_date,
    TXN_DATE::DATE AS txn_date,
    BILLING_AMOUNT_USD::NUMBER(18, 2) AS billing_amount_usd,
    UPPER(TRIM(CURRENCY)) AS currency,
    UPPER(TRIM(MERCHANT_NAME)) AS merchant_name,
    TRIM(MCC_CODE) AS mcc_code,
    NULLIF(UPPER(TRIM(FOAPAL_OVERRIDE_KEY)), '') AS foapal_override_key,
    NULLIF(UPPER(TRIM(SPLIT_TXN_GROUP)), '') AS split_txn_group,
    SOURCE_FILE AS source_file,
    INGESTED_AT AS ingested_at
FROM {{ source('usbank_vcf_raw', 'RAW_T5_TRANSACTIONS') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(TXN_ID)
    ORDER BY INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
