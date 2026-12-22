-- Queries behind the findings in the README. Run against the cms_hospitals database after `dbt build`.

-- 1. Price index by star rating (hospitals with >= 100 Medicare discharges)
select overall_star_rating,
       count(*)                                                              as hospitals,
       round(avg(price_index), 3)                                            as avg_price_index,
       round((percentile_cont(0.5) within group (order by price_index))::numeric, 3) as median_price_index,
       round(avg(total_discharges))                                          as avg_discharges
from analytics_marts.fct_hospital_value
where is_reliable_volume
group by 1
order by 1;

-- 2. Strength of the relationship (Pearson correlation, stars vs. price index)
select round(corr(overall_star_rating, price_index)::numeric, 3) as correlation
from analytics_marts.fct_hospital_value
where is_reliable_volume and overall_star_rating is not null;

-- 3. Value segments
select value_segment, count(*) as hospitals
from analytics_marts.fct_hospital_value
group by 1
order by 2 desc;

-- 4. Chargemaster markup (billed charges / actual payment), national distribution
select round((percentile_cont(0.5) within group (order by markup_ratio))::numeric, 2) as median_markup,
       min(markup_ratio) as min_markup,
       max(markup_ratio) as max_markup
from analytics_marts.fct_drg_markup;

-- 5. Where charges fall below payments (markup < 1): Maryland's all-payer rate setting
select state, count(*) as hospital_drg_rows, round(avg(markup_ratio), 2) as avg_markup
from analytics_marts.fct_drg_markup
where markup_ratio < 1
group by 1
order by 2 desc
limit 5;

-- 6. Illinois sepsis (DRG 871), highest markup first
select hospital_name, avg_charge, avg_total_payment, markup_ratio, discharges
from analytics_marts.fct_drg_markup
where state = 'IL' and drg_code = '871'
order by markup_ratio desc;

-- 7. Illinois high-value hospitals (4-5 stars, below-average price)
select hospital_name, city, overall_star_rating, price_index, total_discharges
from analytics_marts.fct_hospital_value
where state = 'IL' and value_segment = 'High value'
order by price_index;
