with prices as (

    select * from {{ ref('stg_drg_prices') }}

),

benchmarked as (

    select
        ccn,
        drg_code,
        discharges,
        avg_total_payment,
        sum(avg_total_payment * discharges) over (partition by drg_code)
          / sum(discharges)                 over (partition by drg_code)
          as national_avg_payment
    from prices
)

select
    ccn,
    count(*)        as drg_count,
    sum(discharges) as total_discharges,
    round(
        sum(avg_total_payment * discharges)
        / nullif(sum(national_avg_payment * discharges), 0)
    , 3) as price_index
from benchmarked
group by ccn