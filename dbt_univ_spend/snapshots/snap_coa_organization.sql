{% snapshot snap_coa_organization %}
{{
    config(target_schema='SNAPSHOTS', unique_key='organization_code', strategy='timestamp', updated_at='updated_at')
}}
SELECT
    segment_code AS organization_code,
    segment_desc AS org_name,
    dept_name,
    college_code,
    college_name,
    university_name,
    annual_budget_usd,
    updated_at
FROM {{ ref('stg_cruzfly__coa_segments') }}
WHERE segment_type = 'ORGANIZATION'
{% endsnapshot %}
