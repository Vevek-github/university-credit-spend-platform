-- Flattens CruzFly NDJSON VARIANT payloads into 1 row per FOAPAL split allocation
WITH flattened AS (
    SELECT
        r.RAW_JSON:expense_report_id::VARCHAR AS expense_report_id,
        r.RAW_JSON:employee_id::VARCHAR AS employee_id,
        UPPER(r.RAW_JSON:approval_status::VARCHAR) AS approval_status,
        r.RAW_JSON:approved_by::VARCHAR AS approved_by,
        TRY_TO_TIMESTAMP_NTZ(r.RAW_JSON:submitted_at::VARCHAR) AS submitted_at,
        TRIM(r.RAW_JSON:usbank_match_keys:account_number::VARCHAR) AS account_number,
        TRIM(r.RAW_JSON:usbank_match_keys:transaction_reference_number::VARCHAR) AS transaction_reference_number,
        TRIM(r.RAW_JSON:usbank_match_keys:sequence_number::VARCHAR) AS sequence_number,
        r.RAW_JSON:usbank_match_keys:posting_date::DATE AS posting_date,
        f.value:split_seq::NUMBER AS split_seq,
        UPPER(TRIM(f.value:fund_code::VARCHAR)) AS fund_code,
        UPPER(TRIM(f.value:organization_code::VARCHAR)) AS organization_code,
        UPPER(TRIM(f.value:account_code::VARCHAR)) AS account_code,
        UPPER(TRIM(f.value:program_code::VARCHAR)) AS program_code,
        UPPER(TRIM(f.value:activity_code::VARCHAR)) AS activity_code,
        UPPER(TRIM(f.value:location_code::VARCHAR)) AS location_code,
        f.value:allocation_pct::NUMBER(7, 2) AS allocation_pct,
        f.value:allocated_amount_usd::NUMBER(18, 2) AS allocated_amount_usd,
        r.INGESTED_AT AS ingested_at
    FROM {{ source('cruzfly_raw', 'CRUZFLY_EXPENSE_REPORTS') }} r,
    LATERAL FLATTEN(input => r.RAW_JSON:foapal_allocations) f
)
SELECT
    {{ dbt_utils.generate_surrogate_key([
        'account_number',
        'transaction_reference_number',
        'sequence_number',
        'TO_CHAR(posting_date, \'YYYY-MM-DD\')'
    ]) }} AS dim_card_transaction_sk,
    *
FROM flattened
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY account_number, transaction_reference_number, sequence_number, posting_date, split_seq
    ORDER BY submitted_at DESC, ingested_at DESC
) = 1
