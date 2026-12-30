{# Is this a source we may read but not publish? See ADR 0014. #}
{% macro jmi_is_private_source(col) %}
    {{ col }} in ({% for s in var('private_sources') %}'{{ s }}'{% if not loop.last %}, {% endif %}{% endfor %})
{% endmacro %}
