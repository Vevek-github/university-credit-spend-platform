SELECT
    {{ dbt_utils.generate_surrogate_key([
        'TRIM(ACCOUNT_NUMBER)',
        'TRIM(TRANSACTION_REFERENCE_NUMBER)',
        'TRIM(SEQUENCE_NUMBER)',
        'TO_CHAR(POSTING_DATE::DATE, \'YYYY-MM-DD\')'
    ]) }} AS dim_card_transaction_sk,
    'LODGING' AS addendum_type,
    ITEM_SEQUENCE_NUM::NUMBER AS item_sequence_num,
    TRIM(PROPERTY_DESC) AS detail_desc,
    'HOTEL_ROOM' AS commodity_or_class,
    NIGHTS::NUMBER(12, 2) AS quantity_or_days,
    ROOM_RATE_USD::NUMBER(18, 2) AS unit_or_daily_rate,
    (NIGHTS * ROOM_RATE_USD)::NUMBER(18, 2) AS sub_amount,
    COALESCE(TAX_AMOUNT, 0)::NUMBER(18, 2) AS tax_amount,
    UPPER(TRIM(TAX_TYPE)) AS tax_type,
    'LODGING' AS tax_level,
    CHECK_IN_DATE::DATE AS start_date,
    CHECK_OUT_DATE::DATE AS end_date,
    TRIM(CITY_NAME) AS origin_location,
    TRIM(CITY_NAME) AS dest_location
FROM {{ source('usbank_vcf_raw', 'USBANK_VCF_T9_LODGING') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(ACCOUNT_NUMBER), POSTING_DATE::DATE, TRIM(TRANSACTION_REFERENCE_NUMBER), TRIM(SEQUENCE_NUMBER), ITEM_SEQUENCE_NUM
    ORDER BY INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
