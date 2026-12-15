SELECT
    {{ dbt_utils.generate_surrogate_key([
        'dim_card_transaction_sk',
        'addendum_type',
        'item_sequence_num::VARCHAR'
    ]) }} AS FACT_DETAIL_SK,
    dim_card_transaction_sk AS DIM_CARD_TRANSACTION_SK,
    addendum_type AS ADDENDUM_TYPE,
    item_sequence_num AS ITEM_SEQUENCE_NUM,
    detail_desc AS DETAIL_DESC,
    commodity_or_class AS COMMODITY_OR_CLASS,
    quantity_or_days AS QUANTITY_OR_DAYS,
    unit_or_daily_rate AS UNIT_OR_DAILY_RATE,
    sub_amount AS SUB_AMOUNT,
    tax_amount AS TAX_AMOUNT,
    tax_type AS TAX_TYPE,
    tax_level AS TAX_LEVEL,
    start_date AS START_DATE,
    end_date AS END_DATE,
    origin_location AS ORIGIN_LOCATION,
    dest_location AS DEST_LOCATION
FROM {{ ref('int_spend__addenda_detail') }}
