SELECT
    TRIM(TXN_ID) AS txn_id,
    LINE_SEQ::NUMBER AS line_seq,
    TRIM(ITEM_DESC) AS item_desc,
    QUANTITY::NUMBER(12, 2) AS quantity,
    UNIT_COST_USD::NUMBER(18, 2) AS unit_cost_usd,
    TAX_AMOUNT_USD::NUMBER(18, 2) AS tax_amount_usd,
    INGESTED_AT AS ingested_at
FROM {{ source('usbank_vcf_raw', 'RAW_T7_LINE_ITEMS') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(TXN_ID), LINE_SEQ
    ORDER BY INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
