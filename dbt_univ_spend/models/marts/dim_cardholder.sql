WITH current_ch AS (
    SELECT
        cardholder_id,
        cardholder_type,
        first_name,
        last_name,
        email,
        org_code,
        dbt_valid_from AS valid_from,
        dbt_valid_to AS valid_to
    FROM {{ ref('snap_cardholders') }}
    WHERE dbt_valid_to IS NULL
),
current_acc AS (
    SELECT
        card_token,
        cardholder_id,
        masked_pan,
        card_status,
        credit_limit_usd,
        foapal_key
    FROM {{ ref('snap_accounts') }}
    WHERE dbt_valid_to IS NULL
)

SELECT
    ch.cardholder_id,
    ch.cardholder_type,
    ch.first_name,
    ch.last_name,
    CONCAT(ch.first_name, ' ', ch.last_name) AS full_name,
    ch.email,
    ch.org_code,
    f.dept_name,
    f.college_code,
    f.college_name,
    acc.card_token,
    acc.masked_pan,
    acc.card_status,
    acc.credit_limit_usd,
    acc.foapal_key,
    ch.valid_from AS scd_effective_from
FROM current_ch ch
LEFT JOIN current_acc acc
    ON ch.cardholder_id = acc.cardholder_id
LEFT JOIN {{ ref('stg_foapal_hierarchy') }} f
    ON acc.foapal_key = f.foapal_key
