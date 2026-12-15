SELECT
    UPPER(TRIM(SEGMENT_TYPE)) AS segment_type,
    UPPER(TRIM(SEGMENT_CODE)) AS segment_code,
    TRIM(SEGMENT_DESC) AS segment_desc,
    TRIM(DEPT_NAME) AS dept_name,
    UPPER(TRIM(COLLEGE_CODE)) AS college_code,
    TRIM(COLLEGE_NAME) AS college_name,
    TRIM(UNIVERSITY_NAME) AS university_name,
    ANNUAL_BUDGET_USD::NUMBER(18, 2) AS annual_budget_usd,
    UPDATED_AT AS updated_at,
    INGESTED_AT AS ingested_at
FROM {{ source('cruzfly_raw', 'CRUZFLY_COA_SEGMENTS') }}
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY UPPER(TRIM(SEGMENT_TYPE)), UPPER(TRIM(SEGMENT_CODE))
    ORDER BY UPDATED_AT DESC, INGESTED_AT DESC
) = 1
