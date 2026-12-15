SELECT
    {{ dbt_utils.generate_surrogate_key([
        'TRIM(ACCOUNT_NUMBER)',
        'TRIM(TRANSACTION_REFERENCE_NUMBER)',
        'TRIM(SEQUENCE_NUMBER)',
        'TO_CHAR(POSTING_DATE::DATE, \'YYYY-MM-DD\')'
    ]) }} AS dim_card_transaction_sk,
    'AIR_ITINERARY' AS addendum_type,
    LEG_SEQUENCE_NUM::NUMBER AS item_sequence_num,
    TRIM(LEG_DESC) AS detail_desc,
    UPPER(TRIM(CABIN_CLASS)) AS commodity_or_class,
    1::NUMBER(12, 2) AS quantity_or_days,
    LEG_FARE_USD::NUMBER(18, 2) AS unit_or_daily_rate,
    LEG_FARE_USD::NUMBER(18, 2) AS sub_amount,
    COALESCE(TAX_AMOUNT, 0)::NUMBER(18, 2) AS tax_amount,
    UPPER(TRIM(TAX_TYPE)) AS tax_type,
    'ITINERARY_LEG' AS tax_level,
    DEPART_DATE::DATE AS start_date,
    ARRIVE_DATE::DATE AS end_date,
    UPPER(TRIM(ORIGIN_AIRPORT)) AS origin_location,
    UPPER(TRIM(DEST_AIRPORT)) AS dest_location
FROM {{ source('usbank_vcf_raw', 'USBANK_VCF_T15_ITINERARY_LEGS') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(ACCOUNT_NUMBER), POSTING_DATE::DATE, TRIM(TRANSACTION_REFERENCE_NUMBER), TRIM(SEQUENCE_NUMBER), LEG_SEQUENCE_NUM
    ORDER BY INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
