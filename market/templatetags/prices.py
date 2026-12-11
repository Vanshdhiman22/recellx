from django import template
from django.utils.numberformat import format as number_format

register = template.Library()

@register.filter
def inr(value):
    return number_format(value, ".", grouping=(3, 2, 0), thousand_sep=",", force_grouping=True)
