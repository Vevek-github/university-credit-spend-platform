{% snapshot snap_coa_account %}
{{
    config(target_schema='SNAPSHOTS', unique_key='account_code', strategy='timestamp', updated_at='updated_at')
}}
SELECT segment_code AS account_code, segment_desc AS account_desc, updated_at
FROM {{ ref('stg_cruzfly__coa_segments') }}
WHERE segment_type = 'ACCOUNT'
{% endsnapshot %}
