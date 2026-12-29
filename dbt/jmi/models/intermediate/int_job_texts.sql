-- The title and text of each data role as plain text, one row per content_hash.
-- What the skills are looked up in, and what their quotes are taken from.

with adverts as (
    select
        s.content_hash,
        any_value(s.title) as title,
        any_value(s.description_raw) as description_raw
    from {{ ref('stg_job_postings') }} s
    where s.content_hash in (
        select content_hash
        from {{ ref('int_job_postings_deduplicated') }}
        where {{ jmi_is_target_role('title') }}
    )
    group by 1
),

plain as (
    select
        content_hash,
        trim(regexp_replace(
            coalesce(title, '') || '. ' || replace(replace(
                -- Some boards escape their markup, so it is unescaped before the
                -- tags go. A tag starts with a letter: "<200 ms" is text.
                regexp_replace(
                    replace(replace(replace(replace(coalesce(description_raw, ''),
                        '&amp;', '&'), '&lt;', '<'), '&gt;', '>'), '&quot;', '"'),
                    '</?[A-Za-z][^>]*>', ' ', 'g'
                ),
                '&nbsp;', ' '), '&#39;', ''''),
            '\s+', ' ', 'g'
        )) as advert_text
    from adverts
)

select
    content_hash,
    advert_text,
    {{ jmi_words('advert_text') }}        as words,
    lower({{ jmi_words('advert_text') }}) as words_lower
from plain
