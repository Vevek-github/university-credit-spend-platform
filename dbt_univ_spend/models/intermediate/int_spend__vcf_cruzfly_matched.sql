WITH txns AS (
    SELECT * FROM {{ ref('stg_usbank_vcf__transactions') }}
),
alloc_agg AS (
    SELECT
        dim_card_transaction_sk,
        COUNT(*) AS split_count,
        SUM(allocated_amount_usd) AS total_allocated_usd
    FROM {{ ref('stg_cruzfly__expense_allocations') }}
    GROUP BY 1
),
addenda_flags AS (
    SELECT
        dim_card_transaction_sk,
        MIN(addendum_type) AS enhanced_data_type
    FROM {{ ref('int_spend__addenda_detail') }}
    GROUP BY 1
),
-- Allocated splits from CruzFly NDJSON
matched_splits AS (
    SELECT
        t.dim_card_transaction_sk,
        a.split_seq,
        t.account_number,
        t.transaction_reference_number,
        t.sequence_number,
        t.posting_date,
        t.transaction_date,
        t.source_amount,
        t.source_currency,
        a.allocated_amount_usd AS billing_amount,
        t.currency_code,
        ROUND(t.tax_amount * (a.allocation_pct / 100.0), 2) AS tax_amount,
        t.tax_type,
        t.supplier_nm,
        t.mcc_code,
        t.country_code,
        t.source_file,
        a.fund_code,
        a.organization_code,
        a.account_code,
        a.program_code,
        a.activity_code,
        a.location_code,
        a.expense_report_id,
        a.approval_status,
        a.approved_by,
        CASE
            WHEN ABS(agg.total_allocated_usd - t.billing_amount) <= 0.01 THEN 'ALLOCATED'
            ELSE 'PARTIAL_ALLOCATION'
        END AS allocation_status,
        FALSE AS is_unallocated_in_cruzfly,
        COALESCE(af.enhanced_data_type, 'LEVEL1_ONLY') AS enhanced_data_type,
        CASE WHEN t.split_txn_group IS NOT NULL THEN TRUE ELSE FALSE END AS is_split_txn_flag,
        CASE WHEN DAYOFWEEKISO(t.transaction_date) IN (6, 7) THEN TRUE ELSE FALSE END AS is_weekend_spend,
        CASE WHEN t.billing_amount >= 2500 THEN TRUE ELSE FALSE END AS is_high_value_txn,
        t.ingested_at,
        GREATEST(t.ingested_at, COALESCE(a.ingested_at, t.ingested_at)) AS last_updated_at
    FROM txns t
    INNER JOIN {{ ref('stg_cruzfly__expense_allocations') }} a
        ON t.dim_card_transaction_sk = a.dim_card_transaction_sk
    INNER JOIN alloc_agg agg
        ON t.dim_card_transaction_sk = agg.dim_card_transaction_sk
    LEFT JOIN addenda_flags af
        ON t.dim_card_transaction_sk = af.dim_card_transaction_sk
),
-- Unallocated U.S. Bank T5 swipes (missing in CruzFly NDJSON)
unallocated_txns AS (
    SELECT
        t.dim_card_transaction_sk,
        0 AS split_seq,
        t.account_number,
        t.transaction_reference_number,
        t.sequence_number,
        t.posting_date,
        t.transaction_date,
        t.source_amount,
        t.source_currency,
        t.billing_amount,
        t.currency_code,
        t.tax_amount,
        t.tax_type,
        t.supplier_nm,
        t.mcc_code,
        t.country_code,
        t.source_file,
        'UNALLOCATED' AS fund_code,
        'UNALLOCATED' AS organization_code,
        'UNALLOCATED' AS account_code,
        'UNALLOCATED' AS program_code,
        'UNALLOCATED' AS activity_code,
        'UNALLOCATED' AS location_code,
        NULL::VARCHAR AS expense_report_id,
        'UNEXPENSED' AS approval_status,
        NULL::VARCHAR AS approved_by,
        'UNALLOCATED' AS allocation_status,
        TRUE AS is_unallocated_in_cruzfly,
        COALESCE(af.enhanced_data_type, 'LEVEL1_ONLY') AS enhanced_data_type,
        CASE WHEN t.split_txn_group IS NOT NULL THEN TRUE ELSE FALSE END AS is_split_txn_flag,
        CASE WHEN DAYOFWEEKISO(t.transaction_date) IN (6, 7) THEN TRUE ELSE FALSE END AS is_weekend_spend,
        CASE WHEN t.billing_amount >= 2500 THEN TRUE ELSE FALSE END AS is_high_value_txn,
        t.ingested_at,
        t.ingested_at AS last_updated_at
    FROM txns t
    LEFT JOIN alloc_agg agg
        ON t.dim_card_transaction_sk = agg.dim_card_transaction_sk
    LEFT JOIN addenda_flags af
        ON t.dim_card_transaction_sk = af.dim_card_transaction_sk
    WHERE agg.dim_card_transaction_sk IS NULL
)
SELECT * FROM matched_splits
UNION ALL
SELECT * FROM unallocated_txns
