{{ config(materialized='table') }}

-- Which country a posting's own location text names, one row per distinct text.
--
-- Arbeitnow and RemoteOK send a place ("London", "Bern, Bern, Schweiz") and no
-- country. Those rows used to reach the app as "Remote / global", which put
-- offices in London, Paris and Berlin under a label that says the opposite.
--
-- The place names live in the `places` seed. A country named in the text beats a
-- region, and a region beats a city, so "Dublin, OH" is the US. Between two of
-- the same kind the one written first wins. Text that names no known place
-- stays null: "Remote" and "Europe" are not a country.

with locations as (
    select distinct location_raw
    from {{ source('raw', 'raw_job_postings') }}
    where nullif(trim(location_raw), '') is not null
),

-- Lower case, no accents (ł, ø, đ and ß are letters of their own, so
-- strip_accents leaves them), single spaces, and a space at each end so a name can
-- only match as a whole word: "Essen" is not in "Hessen".
normalized as (
    select
        location_raw,
        ' ' || trim(regexp_replace(
            replace(translate(strip_accents(lower(location_raw)), 'łøđ', 'lod'), 'ß', 'ss'),
            '[^a-z0-9]+', ' ', 'g'
        )) || ' ' as place_text
    from locations
),

matches as (
    select
        n.location_raw,
        p.country_code,
        p.place,
        row_number() over (
            partition by n.location_raw
            order by
                case p.kind when 'country' then 1 when 'region' then 2 else 3 end,
                strpos(n.place_text, ' ' || p.place || ' '),
                length(p.place) desc
        ) as _rn
    from normalized n
    join {{ ref('places') }} p
        on contains(n.place_text, ' ' || p.place || ' ')
)

select
    location_raw,
    country_code,
    place as matched_place
from matches
where _rn = 1
