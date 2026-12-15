-- Singular Reconciliation Test:
-- Verifies total GOLD FACT_CARD_TRANSACTION.BILLING_AMOUNT matches RAW USBANK_VCF_T5_TRANSACTIONS
WITH raw_sum AS (
    SELECT COALESCE(SUM(BILLING_AMOUNT), 0)::NUMBER(18, 2) AS raw_total
    FROM {{ source('usbank_vcf_raw', 'USBANK_VCF_T5_TRANSACTIONS') }}
),
gold_sum AS (
    SELECT COALESCE(SUM(BILLING_AMOUNT), 0)::NUMBER(18, 2) AS gold_total
    FROM {{ ref('FACT_CARD_TRANSACTION') }}
)
SELECT
    raw_sum.raw_total,
    gold_sum.gold_total,
    (raw_sum.raw_total - gold_sum.gold_total) AS variance_usd
FROM raw_sum
CROSS JOIN gold_sum
WHERE ABS(raw_sum.raw_total - gold_sum.gold_total) > 0.05
