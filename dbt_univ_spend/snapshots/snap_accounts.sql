{% snapshot snap_accounts %}
{{
    config(
      target_schema='SNAPSHOTS',
      unique_key='card_token',
      strategy='check',
      check_cols=['card_status', 'credit_limit_usd', 'foapal_key']
    )
}}
SELECT
    card_token,
    cardholder_id,
    masked_pan,
    card_status,
    credit_limit_usd,
    foapal_key,
    source_updated_at
FROM {{ ref('stg_vcf_accounts') }}
{% endsnapshot %}
