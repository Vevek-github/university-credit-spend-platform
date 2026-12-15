{% snapshot snap_coa_fund %}
{{
    config(target_schema='SNAPSHOTS', unique_key='fund_code', strategy='timestamp', updated_at='updated_at')
}}
SELECT segment_code AS fund_code, segment_desc AS fund_desc, updated_at
FROM {{ ref('stg_cruzfly__coa_segments') }}
WHERE segment_type = 'FUND'
{% endsnapshot %}
