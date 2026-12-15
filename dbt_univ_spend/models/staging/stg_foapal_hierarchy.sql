SELECT
    UPPER(TRIM(FOAPAL_KEY)) AS foapal_key,
    UPPER(TRIM(FUND_CODE)) AS fund_code,
    TRIM(FUND_DESC) AS fund_desc,
    UPPER(TRIM(ORG_CODE)) AS org_code,
    TRIM(ORG_NAME) AS org_name,
    TRIM(DEPT_NAME) AS dept_name,
    UPPER(TRIM(COLLEGE_CODE)) AS college_code,
    TRIM(COLLEGE_NAME) AS college_name,
    TRIM(UNIVERSITY_NAME) AS university_name,
    UPPER(TRIM(ACCOUNT_CODE)) AS account_code,
    TRIM(ACCOUNT_DESC) AS account_desc,
    UPPER(TRIM(PROGRAM_CODE)) AS program_code,
    UPPER(TRIM(ACTIVITY_CODE)) AS activity_code,
    UPPER(TRIM(LOCATION_CODE)) AS location_code,
    ANNUAL_BUDGET_USD::NUMBER(18, 2) AS annual_budget_usd,
    UPDATED_AT AS updated_at,
    INGESTED_AT AS ingested_at
FROM {{ source('usbank_vcf_raw', 'FOAPAL_HIERARCHY') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY UPPER(TRIM(FOAPAL_KEY))
    ORDER BY UPDATED_AT DESC, INGESTED_AT DESC
) = 1
