SELECT
    {{ dbt_utils.generate_surrogate_key([
        'TRIM(ACCOUNT_NUMBER)',
        'TRIM(TRANSACTION_REFERENCE_NUMBER)',
        'TRIM(SEQUENCE_NUMBER)',
        'TO_CHAR(POSTING_DATE::DATE, \'YYYY-MM-DD\')'
    ]) }} AS dim_card_transaction_sk,
    'CAR_RENTAL' AS addendum_type,
    ITEM_SEQUENCE_NUM::NUMBER AS item_sequence_num,
    TRIM(RENTAL_DESC) AS detail_desc,
    'MIDSIZE' AS commodity_or_class,
    RENTAL_DAYS::NUMBER(12, 2) AS quantity_or_days,
    DAILY_RATE_USD::NUMBER(18, 2) AS unit_or_daily_rate,
    (RENTAL_DAYS * DAILY_RATE_USD)::NUMBER(18, 2) AS sub_amount,
    COALESCE(TAX_AMOUNT, 0)::NUMBER(18, 2) AS tax_amount,
    UPPER(TRIM(TAX_TYPE)) AS tax_type,
    'CAR_RENTAL' AS tax_level,
    PICKUP_DATE::DATE AS start_date,
    RETURN_DATE::DATE AS end_date,
    TRIM(PICKUP_CITY) AS origin_location,
    TRIM(PICKUP_CITY) AS dest_location
FROM {{ source('usbank_vcf_raw', 'USBANK_VCF_T2_CAR_RENTAL') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(ACCOUNT_NUMBER), POSTING_DATE::DATE, TRIM(TRANSACTION_REFERENCE_NUMBER), TRIM(SEQUENCE_NUMBER), ITEM_SEQUENCE_NUM
    ORDER BY INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
