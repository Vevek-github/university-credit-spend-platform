SELECT
    dim_card_transaction_sk AS DIM_CARD_TRANSACTION_SK,
    account_number AS ACCOUNT_NUMBER,
    transaction_reference_number AS TRANSACTION_REFERENCE_NUMBER,
    sequence_number AS SEQUENCE_NUMBER,
    posting_date AS POSTING_DATE
FROM {{ ref('stg_usbank_vcf__transactions') }}
