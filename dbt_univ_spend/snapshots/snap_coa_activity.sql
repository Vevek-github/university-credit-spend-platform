{% snapshot snap_coa_activity %}
{{
    config(target_schema='SNAPSHOTS', unique_key='activity_code', strategy='timestamp', updated_at='updated_at')
}}
SELECT segment_code AS activity_code, segment_desc AS activity_desc, updated_at
FROM {{ ref('stg_cruzfly__coa_segments') }}
WHERE segment_type = 'ACTIVITY'
{% endsnapshot %}
