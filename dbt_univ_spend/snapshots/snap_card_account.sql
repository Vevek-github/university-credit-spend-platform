{% snapshot snap_card_account %}
{{
    config(
      target_schema='SNAPSHOTS',
      unique_key='card_number',
      strategy='check',
      check_cols=[
        'card_type_nm', 'is_virtual_card', 'card_status', 'credit_limit_usd',
        'single_txn_limit_usd', 'first_name', 'middle_name', 'last_name', 'email', 'default_org_code'
      ]
    )
}}
SELECT
    a.card_number,
    a.card_type_nm,
    a.is_virtual_card,
    a.card_status,
    a.credit_limit_usd,
    a.single_txn_limit_usd,
    a.employee_id,
    c.first_name,
    c.middle_name,
    c.last_name,
    c.email,
    c.default_org_code
FROM {{ ref('stg_usbank_vcf__accounts') }} a
LEFT JOIN {{ ref('stg_usbank_vcf__cardholders') }} c
    ON a.employee_id = c.employee_id
{% endsnapshot %}
