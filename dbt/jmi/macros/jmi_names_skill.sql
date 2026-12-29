{# Does a name the LLM wrote stand for this alias? "Apache Airflow" and "Python 3"
   do. A name that is also a word has to be the whole of it, or "go-to-market"
   would be Go; "Go (Golang)" is read without its brackets. #}
{% macro jmi_names_skill(term, aliases) %}
    case
        when {{ aliases }}.match = 'any case'
            then contains(lower({{ jmi_words(term) }}), {{ aliases }}.alias_words_lower)
        else {{ aliases }}.alias_words_lower in (
            lower({{ jmi_words(term) }}),
            lower({{ jmi_words("regexp_replace(" ~ term ~ ", '\(.*\)', '')") }})
        )
    end
{% endmacro %}
