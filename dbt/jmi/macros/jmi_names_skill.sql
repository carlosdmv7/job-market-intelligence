{# Does a name the LLM wrote stand for this alias? "Apache Airflow" and "Tableau
   Desktop" do. A name that needs the LLM has to be the whole of it or
   the first of two words ("R programming"), or "go-to-market" would be Go; "Go
   (Golang)" is read without its brackets. #}
{% macro jmi_names_skill(term, aliases) %}
    case
        when {{ aliases }}.match = 'any case'
            then contains(lower({{ jmi_words(term) }}), {{ aliases }}.alias_words_lower)
        when {{ aliases }}.match = 'as written'
            and contains({{ jmi_words(term) }}, {{ aliases }}.alias_words) then true
        when regexp_matches(trim({{ jmi_words(term) }}), '^\S+ \S+$')
            and starts_with(lower({{ jmi_words(term) }}), {{ aliases }}.alias_words_lower) then true
        else {{ aliases }}.alias_words_lower in (
            lower({{ jmi_words(term) }}),
            lower({{ jmi_words("regexp_replace(" ~ term ~ ", '\(.*\)', '')") }})
        )
    end
{% endmacro %}
