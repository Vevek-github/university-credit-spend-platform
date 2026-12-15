SELECT
    TRIM(CARD_NUMBER) AS card_number,
    TRIM(EMPLOYEE_ID) AS employee_id,
    TRIM(CARD_TYPE_NM) AS card_type_nm,
    IS_VIRTUAL_CARD::BOOLEAN AS is_virtual_card,
    UPPER(TRIM(CARD_STATUS)) AS card_status,
    CREDIT_LIMIT_USD::NUMBER(18, 2) AS credit_limit_usd,
    SINGLE_TXN_LIMIT_USD::NUMBER(18, 2) AS single_txn_limit_usd,
    SOURCE_UPDATED_AT AS source_updated_at,
    INGESTED_AT AS ingested_at
FROM {{ source('usbank_vcf_raw', 'USBANK_VCF_T3_ACCOUNTS') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY TRIM(CARD_NUMBER)
    ORDER BY SOURCE_UPDATED_AT DESC, INGESTED_AT DESC, FILE_ROW_NUMBER DESC
) = 1
