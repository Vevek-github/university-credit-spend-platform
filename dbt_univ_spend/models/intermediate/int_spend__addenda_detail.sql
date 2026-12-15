SELECT * FROM {{ ref('stg_usbank_vcf__line_items') }}
UNION ALL
SELECT * FROM {{ ref('stg_usbank_vcf__lodging') }}
UNION ALL
SELECT * FROM {{ ref('stg_usbank_vcf__car_rental') }}
UNION ALL
SELECT * FROM {{ ref('stg_usbank_vcf__itinerary_legs') }}
