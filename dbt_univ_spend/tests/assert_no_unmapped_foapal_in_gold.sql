-- Singular Quality Gate Test:
-- Fails if any transaction in GOLD has an unmapped FOAPAL key
SELECT
    txn_id,
    foapal_key,
    billing_amount_usd
FROM {{ ref('fct_card_spend') }}
WHERE is_unmapped_foapal = TRUE
