WITH college_totals AS (
    SELECT
        DATE_TRUNC('MONTH', posting_date)::DATE AS spend_month,
        college_code,
        college_name,
        COUNT(DISTINCT txn_id) AS txn_count,
        COUNT(DISTINCT cardholder_id) AS active_cardholders,
        COUNT(DISTINCT merchant_name) AS unique_merchants,
        SUM(billing_amount_usd) AS total_spend_usd,
        AVG(billing_amount_usd) AS avg_txn_usd,
        SUM(CASE WHEN is_split_txn_flag OR is_weekend_spend OR is_high_value_txn THEN 1 ELSE 0 END) AS policy_exception_count
    FROM {{ ref('fct_card_spend') }}
    GROUP BY 1, 2, 3
),
univ_month AS (
    SELECT
        spend_month,
        SUM(total_spend_usd) AS univ_monthly_spend_usd
    FROM college_totals
    GROUP BY 1
)

SELECT
    c.spend_month,
    c.college_code,
    c.college_name,
    c.txn_count,
    c.active_cardholders,
    c.unique_merchants,
    c.total_spend_usd,
    ROUND(c.avg_txn_usd, 2) AS avg_txn_usd,
    u.univ_monthly_spend_usd,
    ROUND(DIV0(c.total_spend_usd, u.univ_monthly_spend_usd) * 100, 2) AS share_of_univ_spend_pct,
    c.policy_exception_count
FROM college_totals c
INNER JOIN univ_month u
    ON c.spend_month = u.spend_month
