SELECT
    foapal_key,
    fund_code,
    fund_desc,
    org_code,
    org_name,
    dept_name,
    college_code,
    college_name,
    university_name,
    account_code,
    account_desc,
    program_code,
    activity_code,
    location_code,
    annual_budget_usd,
    updated_at
FROM {{ ref('stg_foapal_hierarchy') }}
