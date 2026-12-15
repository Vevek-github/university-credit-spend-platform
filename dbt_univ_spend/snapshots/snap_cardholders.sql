{% snapshot snap_cardholders %}
{{
    config(
      target_schema='SNAPSHOTS',
      unique_key='cardholder_id',
      strategy='timestamp',
      updated_at='source_updated_at',
      invalidate_hard_deletes=True
    )
}}
SELECT
    cardholder_id,
    cardholder_type,
    first_name,
    last_name,
    email,
    org_code,
    source_updated_at
FROM {{ ref('stg_vcf_cardholders') }}
{% endsnapshot %}
