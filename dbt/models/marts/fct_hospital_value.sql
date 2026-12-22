with price_index as (

    select * from {{ ref('int_hospital_price_index') }}

),

hospitals as (

    select * from {{ ref('stg_hospitals') }}

)

select
    price_index.ccn,
    hospitals.hospital_name,
    hospitals.city,
    hospitals.state,
    hospitals.hospital_ownership,
    hospitals.overall_star_rating,
    price_index.drg_count,
    price_index.total_discharges,
    price_index.price_index,
    (price_index.total_discharges >= 100) as is_reliable_volume,
    case
        when (hospitals.overall_star_rating is null) or (price_index.total_discharges < 100) then 'Insufficient data'
        when (hospitals.overall_star_rating>3) and (price_index.price_index < 1) then 'High value'
        when (hospitals.overall_star_rating>3) then 'Premium'
        when (price_index.price_index < 1) then 'Budget'
        else 'Poor value'
    end as value_segment
from price_index
left join hospitals on hospitals.ccn = price_index.ccn