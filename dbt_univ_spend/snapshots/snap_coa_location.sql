{% snapshot snap_coa_location %}
{{
    config(target_schema='SNAPSHOTS', unique_key='location_code', strategy='timestamp', updated_at='updated_at')
}}
SELECT segment_code AS location_code, segment_desc AS location_desc, updated_at
FROM {{ ref('stg_cruzfly__coa_segments') }}
WHERE segment_type = 'LOCATION'
{% endsnapshot %}
