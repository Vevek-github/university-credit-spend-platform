SELECT
    {{ dbt_utils.generate_surrogate_key(['country_code']) }} AS DIM_COUNTRY_SK,
    UPPER(TRIM(country_code)) AS COUNTRY_CODE,
    TRIM(country_nm) AS COUNTRY_NM,
    TRIM(region_nm) AS REGION_NM
FROM {{ ref('country_lookup') }}
