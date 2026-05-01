with source as (
    select * from {{ source('boston_marathon', 'results') }}
),

cleaned as (
    select
        race_year,
        era,
        bib_number,
        first_name,
        last_name,
        coalesce(full_name, first_name || ' ' || last_name) as full_name,
        gender,
        age,
        city,
        state,
        country_of_res,
        official_time,
        official_time_seconds,
        overall_rank,
        gender_rank,
        division_rank,
        pace,
        half_split,
        source_file
    from source
    where race_year is not null
      and official_time_seconds is not null
      and official_time_seconds > 0
)

select * from cleaned
