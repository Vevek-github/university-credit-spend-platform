SELECT
    {{ dbt_utils.generate_surrogate_key(['TRIM(CARD_TOKEN)', 'TRIM(CYCLE_ID)']) }} AS balance_sk,
    TRIM(CARD_TOKEN) AS card_token,
    TRIM(CYCLE_ID) AS cycle_id,
    PREV_BALANCE_USD::NUMBER(18, 2) AS prev_balance_usd,
    PAYMENT_AMOUNT_USD::NUMBER(18, 2) AS payment_amount_usd,
    ENDING_BALANCE_USD::NUMBER(18, 2) AS ending_balance_usd,
    AS_OF_DATE::DATE AS as_of_date,
    SOURCE_FILE AS source_file,
    INGESTED_AT AS ingested_at
FROM {{ source('usbank_vcf_raw', 'RAW_T1_BALANCES') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(CARD_TOKEN), TRIM(CYCLE_ID)
    ORDER BY AS_OF_DATE DESC, INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
