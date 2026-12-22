with prices as (

    select * from {{ ref('stg_drg_prices') }}

),

hospitals as (

    select * from {{ ref('stg_hospitals') }}

)

select
    prices.ccn,
    hospitals.hospital_name,
    hospitals.state,
    hospitals.overall_star_rating,
    prices.drg_code,
    prices.drg_description,
    prices.discharges,
    prices.avg_charge,
    prices.avg_total_payment,
    round(prices.avg_charge / nullif(prices.avg_total_payment, 0), 2) as markup_ratio
from prices
left join hospitals on hospitals.ccn = prices.ccn