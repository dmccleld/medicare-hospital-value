with source as (

    select * from {{ source('cms', 'hospital_general_info') }}

)

select
    facility_id as ccn,
    facility_name as hospital_name,
    city_town as city,
    state,
    hospital_type,
    hospital_ownership,
    (emergency_services = 'Yes') as has_emergency_services,
    nullif(hospital_overall_rating, 'Not Available')::int as overall_star_rating
from source