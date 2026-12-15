{% snapshot snap_coa_program %}
{{
    config(target_schema='SNAPSHOTS', unique_key='program_code', strategy='timestamp', updated_at='updated_at')
}}
SELECT segment_code AS program_code, segment_desc AS program_desc, updated_at
FROM {{ ref('stg_cruzfly__coa_segments') }}
WHERE segment_type = 'PROGRAM'
{% endsnapshot %}
