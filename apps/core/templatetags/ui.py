import re

from django import template
from django.utils import timezone
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def icon(name, cls=""):
    return mark_safe(f'<svg class="i {escape(cls)}" aria-hidden="true" focusable="false"><use href="#i-{escape(name)}"/></svg>')


@register.filter
def chat_time(value):
    """WhatsApp-style: time today, 'Yesterday', weekday this week, else date."""
    if not value:
        return ""
    value = timezone.localtime(value)
    today = timezone.localdate()
    days = (today - value.date()).days
    if days == 0:
        return value.strftime("%H:%M")
    if days == 1:
        return "Yesterday"
    if days < 7:
        return value.strftime("%a")
    return value.strftime("%d %b")


@register.filter
def initials(value):
    parts = [p for p in re.split(r"\s+", str(value or "").strip()) if p]
    return "".join(p[0] for p in parts[:2]).upper() or "?"


@register.filter
def urgency_class(value):
    return {"emergency": "is-emergency", "urgent": "is-urgent"}.get(value, "is-routine")


@register.filter
def paragraphs(value):
    """Plain text -> safe HTML paragraphs and bullet lists (used for admin-entered guide text)."""
    blocks = re.split(r"\n\s*\n", str(value or "").strip())
    out = []
    for block in blocks:
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if lines and all(l.startswith("- ") for l in lines):
            out.append("<ul>" + "".join(f"<li>{escape(l[2:])}</li>" for l in lines) + "</ul>")
        elif lines:
            out.append("<p>" + "<br>".join(escape(l) for l in lines) + "</p>")
    return mark_safe("".join(out))


@register.filter
def telhref(value):
    return re.sub(r"[^\d+]", "", str(value or ""))


@register.filter
def get_item(d, key):
    return d.get(key)


@register.filter
def person(user, fallback="Executive"):
    """Display name for a possibly-missing user (accounts can be deleted)."""
    if not user:
        return fallback
    return user.get_full_name() or user.username
