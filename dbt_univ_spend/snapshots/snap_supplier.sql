{% snapshot snap_supplier %}
{{
    config(
      target_schema='SNAPSHOTS',
      unique_key='supplier_nm',
      strategy='check',
      check_cols=['merchant_category', 'country_location', 'merchant_city', 'merchant_postal_code']
    )
}}
SELECT
    supplier_nm,
    mcc_code AS merchant_category,
    country_code AS country_location,
    merchant_city,
    merchant_postal_code
FROM {{ ref('stg_usbank_vcf__transactions') }}
QUALIFY ROW_NUMBER() OVER (PARTITION BY supplier_nm ORDER BY posting_date DESC, ingested_at DESC) = 1
{% endsnapshot %}
