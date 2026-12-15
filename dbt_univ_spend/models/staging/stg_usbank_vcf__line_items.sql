SELECT
    {{ dbt_utils.generate_surrogate_key([
        'TRIM(ACCOUNT_NUMBER)',
        'TRIM(TRANSACTION_REFERENCE_NUMBER)',
        'TRIM(SEQUENCE_NUMBER)',
        'TO_CHAR(POSTING_DATE::DATE, \'YYYY-MM-DD\')'
    ]) }} AS dim_card_transaction_sk,
    'LINE_ITEM' AS addendum_type,
    ITEM_SEQUENCE_NUM::NUMBER AS item_sequence_num,
    TRIM(DETAIL_DESC) AS detail_desc,
    TRIM(COMMODITY_CODE) AS commodity_or_class,
    QUANTITY::NUMBER(12, 2) AS quantity_or_days,
    UNIT_COST_USD::NUMBER(18, 2) AS unit_or_daily_rate,
    (QUANTITY * UNIT_COST_USD)::NUMBER(18, 2) AS sub_amount,
    COALESCE(TAX_AMOUNT, 0)::NUMBER(18, 2) AS tax_amount,
    UPPER(TRIM(TAX_TYPE)) AS tax_type,
    'LINE_ITEM' AS tax_level,
    NULL::DATE AS start_date,
    NULL::DATE AS end_date,
    NULL::VARCHAR AS origin_location,
    NULL::VARCHAR AS dest_location
FROM {{ source('usbank_vcf_raw', 'USBANK_VCF_T7_LINE_ITEMS') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(ACCOUNT_NUMBER), POSTING_DATE::DATE, TRIM(TRANSACTION_REFERENCE_NUMBER), TRIM(SEQUENCE_NUMBER), ITEM_SEQUENCE_NUM
    ORDER BY INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
