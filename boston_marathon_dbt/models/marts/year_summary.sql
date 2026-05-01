with performance as (
    select * from {{ ref('race_performance') }}
),

summary as (
    select
        race_year,
        era,
        race_date,
        conditions,
        difficulty_category,
        temp_avg_f,
        humidity_avg_pct,
        wind_avg_mph,
        wind_max_mph,
        precip_total_in,
        wbgt_f,
        count(*)                                          as total_finishers,
        count_if(gender = 'M')                           as male_finishers,
        count_if(gender = 'F')                           as female_finishers,
        round(avg(official_time_seconds) / 60, 1)        as avg_finish_minutes,
        round(min(official_time_seconds) / 60, 1)        as winning_time_minutes,
        round(avg(age), 1)                               as avg_age,
        count(distinct country_of_res)                   as countries_represented,
        round(avg(case when gender = 'M'
            then official_time_seconds end) / 60, 1)     as avg_finish_minutes_male,
        round(avg(case when gender = 'F'
            then official_time_seconds end) / 60, 1)     as avg_finish_minutes_female
    from performance
    group by 1,2,3,4,5,6,7,8,9,10,11
)

select * from summary
order by race_year
