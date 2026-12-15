SELECT
    {{ dbt_utils.generate_surrogate_key([
        'TRIM(ACCOUNT_NUMBER)',
        'TRIM(TRANSACTION_REFERENCE_NUMBER)',
        'TRIM(SEQUENCE_NUMBER)',
        'TO_CHAR(POSTING_DATE::DATE, \'YYYY-MM-DD\')'
    ]) }} AS dim_card_transaction_sk,
    TRIM(ACCOUNT_NUMBER) AS account_number,
    TRIM(TRANSACTION_REFERENCE_NUMBER) AS transaction_reference_number,
    TRIM(SEQUENCE_NUMBER) AS sequence_number,
    POSTING_DATE::DATE AS posting_date,
    TRANSACTION_DATE::DATE AS transaction_date,
    SOURCE_AMOUNT::NUMBER(18, 2) AS source_amount,
    UPPER(TRIM(SOURCE_CURRENCY)) AS source_currency,
    BILLING_AMOUNT::NUMBER(18, 2) AS billing_amount,
    UPPER(TRIM(CURRENCY_CODE)) AS currency_code,
    COALESCE(TAX_AMOUNT, 0)::NUMBER(18, 2) AS tax_amount,
    UPPER(TRIM(TAX_TYPE)) AS tax_type,
    UPPER(TRIM(SUPPLIER_NM)) AS supplier_nm,
    TRIM(MCC_CODE) AS mcc_code,
    UPPER(TRIM(COUNTRY_CODE)) AS country_code,
    TRIM(MERCHANT_CITY) AS merchant_city,
    TRIM(MERCHANT_POSTAL_CODE) AS merchant_postal_code,
    UPPER(TRIM(PAYMENT_CHANNEL)) AS payment_channel,
    NULLIF(TRIM(SPLIT_TXN_GROUP), '') AS split_txn_group,
    TRIM(SOURCE_FILE) AS source_file,
    INGESTED_AT AS ingested_at
FROM {{ source('usbank_vcf_raw', 'USBANK_VCF_T5_TRANSACTIONS') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(ACCOUNT_NUMBER), TRIM(TRANSACTION_REFERENCE_NUMBER), TRIM(SEQUENCE_NUMBER), POSTING_DATE::DATE
    ORDER BY INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
