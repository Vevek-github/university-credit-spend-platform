SELECT
    f.college_code,
    f.college_name,
    f.org_code,
    f.dept_name,
    f.fund_code,
    f.fund_desc,
    f.account_code,
    f.account_desc,
    DATE_TRUNC('MONTH', s.posting_date)::DATE AS spend_month,
    COUNT(DISTINCT s.txn_id) AS txn_count,
    COUNT(DISTINCT s.cardholder_id) AS active_cardholders,
    SUM(s.billing_amount_usd) AS total_spend_usd,
    MAX(f.annual_budget_usd) AS annual_budget_usd,
    ROUND(DIV0(SUM(s.billing_amount_usd), MAX(f.annual_budget_usd)) * 100, 2) AS budget_utilization_pct,
    SUM(CASE WHEN s.is_split_txn_flag THEN 1 ELSE 0 END) AS split_txn_flags,
    SUM(CASE WHEN s.is_weekend_spend THEN 1 ELSE 0 END) AS weekend_txn_flags,
    SUM(CASE WHEN s.is_high_value_txn THEN 1 ELSE 0 END) AS high_value_txn_flags
FROM {{ ref('fct_card_spend') }} s
INNER JOIN {{ ref('dim_foapal_org') }} f
    ON s.foapal_key = f.foapal_key
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9
