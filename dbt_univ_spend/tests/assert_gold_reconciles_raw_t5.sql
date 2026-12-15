-- Singular Reconciliation Test:
-- Asserts that total GOLD fct_card_spend matches total parsed RAW_T5_TRANSACTIONS
WITH raw_sum AS (
    SELECT COALESCE(SUM(BILLING_AMOUNT_USD), 0)::NUMBER(18, 2) AS raw_total
    FROM {{ source('usbank_vcf_raw', 'RAW_T5_TRANSACTIONS') }}
),
gold_sum AS (
    SELECT COALESCE(SUM(billing_amount_usd), 0)::NUMBER(18, 2) AS gold_total
    FROM {{ ref('fct_card_spend') }}
)
SELECT
    raw_sum.raw_total,
    gold_sum.gold_total,
    (raw_sum.raw_total - gold_sum.gold_total) AS variance_usd
FROM raw_sum
CROSS JOIN gold_sum
WHERE ABS(raw_sum.raw_total - gold_sum.gold_total) > 0.01
