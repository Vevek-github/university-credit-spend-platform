SELECT
    b.balance_sk,
    b.card_token,
    a.cardholder_id,
    b.cycle_id,
    b.as_of_date,
    b.prev_balance_usd,
    b.payment_amount_usd,
    b.ending_balance_usd,
    a.credit_limit_usd,
    ROUND(DIV0(b.ending_balance_usd, a.credit_limit_usd) * 100, 2) AS utilization_pct,
    a.foapal_key,
    f.org_code,
    f.dept_name,
    f.college_code,
    f.college_name,
    f.university_name,
    b.ingested_at
FROM {{ ref('stg_vcf_balances') }} b
LEFT JOIN {{ ref('stg_vcf_accounts') }} a
    ON b.card_token = a.card_token
LEFT JOIN {{ ref('stg_foapal_hierarchy') }} f
    ON a.foapal_key = f.foapal_key
