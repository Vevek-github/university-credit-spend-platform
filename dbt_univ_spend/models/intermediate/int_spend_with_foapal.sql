WITH line_item_agg AS (
    SELECT
        txn_id,
        COUNT(*) AS line_item_count,
        SUM(tax_amount_usd) AS total_tax_usd
    FROM {{ ref('stg_vcf_line_items') }}
    GROUP BY txn_id
)

SELECT
    t.txn_id,
    t.card_token,
    a.cardholder_id,
    ch.cardholder_type,
    t.posting_date,
    t.txn_date,
    t.billing_amount_usd,
    t.currency,
    t.merchant_name,
    t.mcc_code,
    COALESCE(m.mcc_category, 'Unclassified') AS mcc_category,
    COALESCE(m.spend_risk_tier, 'MEDIUM') AS spend_risk_tier,
    COALESCE(t.foapal_override_key, a.foapal_key) AS effective_foapal_key,
    f.fund_code,
    f.org_code,
    f.dept_name,
    f.college_code,
    f.college_name,
    f.university_name,
    f.account_code,
    f.program_code,
    f.activity_code,
    f.location_code,
    COALESCE(li.line_item_count, 0) AS line_item_count,
    COALESCE(li.total_tax_usd, 0)::NUMBER(18, 2) AS total_tax_usd,
    CASE WHEN f.foapal_key IS NULL THEN TRUE ELSE FALSE END AS is_unmapped_foapal,
    CASE WHEN t.split_txn_group IS NOT NULL THEN TRUE ELSE FALSE END AS is_split_txn_flag,
    CASE WHEN DAYOFWEEKISO(t.txn_date) IN (6, 7) THEN TRUE ELSE FALSE END AS is_weekend_spend,
    CASE WHEN t.billing_amount_usd >= 2500 THEN TRUE ELSE FALSE END AS is_high_value_txn,
    t.source_file,
    t.ingested_at
FROM {{ ref('stg_vcf_transactions') }} t
LEFT JOIN {{ ref('stg_vcf_accounts') }} a
    ON t.card_token = a.card_token
LEFT JOIN {{ ref('stg_vcf_cardholders') }} ch
    ON a.cardholder_id = ch.cardholder_id
LEFT JOIN {{ ref('stg_foapal_hierarchy') }} f
    ON COALESCE(t.foapal_override_key, a.foapal_key) = f.foapal_key
LEFT JOIN {{ ref('mcc_category_map') }} m
    ON t.mcc_code = m.mcc_code::VARCHAR
LEFT JOIN line_item_agg li
    ON t.txn_id = li.txn_id
