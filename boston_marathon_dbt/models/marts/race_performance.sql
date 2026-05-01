with results as (
    select * from {{ ref('stg_results') }}
),

weather as (
    select * from {{ ref('stg_weather') }}
),

joined as (
    select
        r.race_year,
        r.era,
        r.bib_number,
        r.full_name,
        r.gender,
        r.age,
        r.city,
        r.state,
        r.country_of_res,
        r.official_time,
        r.official_time_seconds,
        r.overall_rank,
        r.gender_rank,
        r.division_rank,
        r.pace,
        r.half_split,
        -- Weather context
        w.race_date,
        w.temp_avg_f,
        w.humidity_avg_pct,
        w.wind_avg_mph,
        w.wind_max_mph,
        w.precip_total_in,
        w.wbgt_f,
        w.conditions,
        w.difficulty_category
    from results r
    left join weather w
        on r.race_year = w.race_year
)

select * from joined
