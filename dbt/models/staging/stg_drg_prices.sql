with source as (

    select * from {{ source('cms', 'inpatient_by_provider_drg_2024' ) }}

)

select
    rndrng_prvdr_ccn as ccn,
    drg_cd as drg_code,
    drg_desc as drg_description,
    tot_dschrgs::int as discharges,
    avg_submtd_cvrd_chrg::numeric(12,2) as avg_charge,
    avg_tot_pymt_amt::numeric(12,2) as avg_total_payment,
    avg_mdcr_pymt_amt::numeric(12,2) as avg_medicare_payment
from source