WITH period_cards AS (
    SELECT DISTINCT
        p.file_name,
        a.card_type_nm,
        p.period,
        p.billing_start_date,
        p.billing_end_date
    FROM {{ ref('stg_usbank_vcf__period') }} p
    CROSS JOIN (SELECT DISTINCT card_type_nm FROM {{ ref('stg_usbank_vcf__accounts') }}) a
)
SELECT
    {{ dbt_utils.generate_surrogate_key(['file_name', 'card_type_nm', 'period']) }} AS BILLING_PERIOD_SK,
    file_name AS FILE_NAME,
    card_type_nm AS CARD_TYPE_NM,
    period AS PERIOD,
    billing_start_date AS BILLING_START_DATE,
    billing_end_date AS BILLING_END_DATE
FROM period_cards
