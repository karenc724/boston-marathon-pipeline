with source as (
    select * from {{ source('boston_marathon', 'race_weather_v2') }}
),

cleaned as (
    select
        race_year,
        race_date,
        temp_avg_f,
        temp_max_f,
        temp_min_f,
        humidity_avg_pct,
        dew_point_avg_f,
        precip_total_in,
        wind_avg_mph,
        wind_max_mph,
        wbgt_f,
        conditions,
        case
            when wbgt_f >= 65 then 'Oppressive'
            when wbgt_f >= 55 then 'Very Hard'
            when wbgt_f >= 50 then 'Hard'
            else 'Moderate'
        end as difficulty_category
    from source
    where race_year is not null
)

select * from cleaned
