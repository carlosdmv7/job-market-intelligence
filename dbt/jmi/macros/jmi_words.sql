{# A text as single-spaced words, with a space at each end, so a name can only
   match as whole words: "java" is not in "javascript". `+` and `#` belong to a
   word (C++, C#); every other sign separates two ("CI/CD" is "CI CD"). Capitals
   are kept, because "Excel" and "excel" are different words in an advert. #}
{% macro jmi_words(col) %}
    ' ' || trim(regexp_replace(coalesce({{ col }}, ''), '[^\p{L}\p{N}+#]+', ' ', 'g')) || ' '
{% endmacro %}
