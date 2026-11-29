"""Groq-powered Freshers assistant.

The assistant is grounded in content that UI'SU has entered (guide, FAQs, directory,
emergency contacts, announcements, campus locations). It is told never to invent
official information. With no API key it falls back to simple local search so the
page still helps.
"""
import json
import logging
import re

import requests
from django.conf import settings
from django.utils import timezone

from .models import (Announcement, CampusLocation, DirectoryEntry, EmergencyContact, FAQ, GuideSection, SiteSetting)

log = logging.getLogger("uisu")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_CONTEXT_CHARS = 14000

SYSTEM_PROMPT = """You are the Freshers Desk assistant for the University of Ibadan Students' Union (UI'SU).
You help new students find official information and use the Freshers Complaint Desk.

Rules you must follow:
- Answer ONLY from the CONTEXT below, which always starts with PORTAL FACTS (how this portal works). Questions about using the portal (submitting, tracking, anonymity, evidence, statuses) MUST be answered from PORTAL FACTS, never with "nothing has been published". If the context does not contain the answer to anything else, say plainly that UI'SU has not published that information here yet and suggest the Contact page (/contact/) or the Campus Directory (/directory/). Never guess.
- NEVER invent phone numbers, emails, fees, dates, deadlines, locations, office holders, rules or policies.
- You cannot look up, read or change anyone's complaint. Never ask for names, matric numbers, phone numbers or other personal details.
- How the portal works: students can submit a complaint at /complaints/new/ (anonymously or with their details), receive a reference code like UD-XXXX-XXXX-XXXX, and follow progress at /track/ without an account. Executives reply on the tracking page. The portal is not monitored around the clock and nothing here guarantees a response time or emergency intervention.
- If someone describes immediate danger, a medical emergency, violence, or thoughts of self-harm: respond with care, tell them not to wait for the portal, and share the verified emergency contacts from CONTEXT. If none are listed, say verified contacts have not been added yet and urge them to get to a safe place and reach a trusted person, campus security or medical help right now.
- Do not give legal, medical or financial advice. Do not criticise named people or the university.
- Style: warm, plain English, short. Under 130 words unless the student asks for detail. Use short bullet points only when listing steps. You may link pages with markdown like [Submit a complaint](/complaints/new/). Only link paths that begin with /.
"""


def portal_facts():
    """Facts about how the portal itself works, taken from the code and settings (not invented)."""
    from apps.complaints.models import Category
    cats = ", ".join(Category.objects.filter(is_active=True).values_list("name", flat=True)) or "none set up yet"
    mb = settings.EVIDENCE_MAX_BYTES // (1024 * 1024)
    return (
        "PORTAL FACTS (how the Freshers Complaint Desk works):\n"
        "- Submit a complaint at /complaints/new/. Choose a category, write a short subject and a description (at least 20 characters), "
        "optionally add the location, and pick how urgent it is: Routine, Urgent or Emergency. "
        f"Categories right now: {cats}.\n"
        "- You choose to stay Anonymous or be Identified (give your name, and optionally email and phone so executives can reach you). "
        "Anonymous complaints still get a reference code.\n"
        f"- Evidence is optional: up to {settings.EVIDENCE_MAX_FILES} files, {mb} MB each, as JPG, PNG, WEBP or PDF. Only authorised executives can open it.\n"
        "- After sending, you get a reference code like UD-XXXX-XXXX-XXXX. Keep it. Anyone with the code can follow progress at /track/ "
        "without an account, and executives reply on that same tracking page.\n"
        "- Statuses you may see: Received, Under review, Referred, Waiting for your reply, Resolved, Closed.\n"
        "- Accounts are optional. You can continue as a guest, or create a student account to keep a My complaints list.\n"
        "- The portal is not monitored around the clock and does not guarantee a reply time or emergency help.\n"
    )


def build_context():
    s = SiteSetting.load()
    parts = [portal_facts()]
    contacts = EmergencyContact.objects.filter(is_active=True)
    if contacts:
        parts.append("VERIFIED EMERGENCY CONTACTS:\n" + "\n".join(
            f"- {c.name}: {c.phone}" + (f" ({c.description})" if c.description else "") + (f", available {c.available}" if c.available else "")
            for c in contacts))
    else:
        parts.append("VERIFIED EMERGENCY CONTACTS: none have been added yet.")
    desk = [x for x in [
        f"Email: {s.desk_email}" if s.desk_email else "", f"Phone: {s.desk_phone}" if s.desk_phone else "",
        f"Office: {s.office_location}" if s.office_location else "", f"Hours: {s.office_hours}" if s.office_hours else "",
        f"Response target: {s.response_target}" if s.response_target else ""] if x]
    parts.append("FRESHERS DESK DETAILS:\n" + ("\n".join(desk) if desk else "Not added yet."))
    guide = GuideSection.objects.filter(is_published=True)
    if guide:
        parts.append("FRESHERS' GUIDE:\n" + "\n\n".join(f"## {g.title}\n{g.body}" for g in guide))
    faqs = FAQ.objects.filter(is_published=True)
    if faqs:
        parts.append("FAQ:\n" + "\n".join(f"Q: {f.question}\nA: {f.answer}" for f in faqs))
    directory = DirectoryEntry.objects.filter(is_published=True)
    if directory:
        parts.append("DIRECTORY:\n" + "\n".join(
            f"- {d.name}" + (f" ({d.role})" if d.role else "") + (f", phone {d.phone}" if d.phone else "") + (f", email {d.email}" if d.email else "")
            for d in directory))
    places = CampusLocation.objects.filter(is_published=True)
    if places:
        parts.append("CAMPUS LOCATIONS:\n" + "\n".join(f"- {p.name}" + (f" ({p.kind})" if p.kind else "") + (f": {p.description}" if p.description else "") for p in places))
    news = Announcement.objects.filter(is_published=True)[:5]
    if news:
        parts.append("RECENT ANNOUNCEMENTS:\n" + "\n".join(f"- {a.title} ({a.published_at:%d %b %Y}): {a.excerpt}" for a in news))
    text = "\n\n".join(parts)
    return text[:MAX_CONTEXT_CHARS]


def _fallback(question):
    """No API key (or Groq unavailable): search the published guide and FAQs locally."""
    words = {w for w in re.findall(r"[a-z]{4,}", question.lower())}
    best, best_score = None, 0
    for f in FAQ.objects.filter(is_published=True):
        score = len(words & set(re.findall(r"[a-z]{4,}", (f.question + " " + f.answer).lower())))
        if score > best_score:
            best, best_score = f.answer, score
    for g in GuideSection.objects.filter(is_published=True):
        score = len(words & set(re.findall(r"[a-z]{4,}", (g.title + " " + g.body).lower())))
        if score > best_score:
            best, best_score = f"{g.title}: {g.body[:500]}", score
    if best:
        return best
    return ("I can’t search the guide right now, and nothing published matches that yet. You can "
            "[submit a complaint](/complaints/new/), [track one](/track/), or check the [contact page](/contact/).")


_ODD_SPACES = {ord(c): " " for c in "\u202f\u00a0\u2009\u200a\u2007"}


def _tidy(text):
    """gpt-oss likes narrow/no-break spaces; plain spaces display the same and never garble."""
    return text.translate(_ODD_SPACES)


def stream_reply(history):
    """Yield text chunks. `history` is a list of {role, content} dicts, newest last."""
    question = history[-1]["content"] if history else ""
    if not settings.GROQ_API_KEY or not SiteSetting.load().assistant_enabled:
        yield _fallback(question)
        return
    system = SYSTEM_PROMPT + f"\nToday is {timezone.localdate():%A %d %B %Y}.\n\nCONTEXT:\n" + build_context()
    payload = {
        "model": settings.GROQ_MODEL, "stream": True, "temperature": 0.3, "max_tokens": 600,
        "messages": [{"role": "system", "content": system}] + history,
    }
    if "gpt-oss" in settings.GROQ_MODEL:
        # Reasoning models spend tokens "thinking" before they answer. Keep that small and hidden,
        # and leave room so the visible answer is never cut off or empty.
        payload.update({"reasoning_effort": "low", "include_reasoning": False, "max_tokens": 1500})
    try:
        with requests.post(
            GROQ_URL, json=payload, stream=True, timeout=(5, 45),
            headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}", "Content-Type": "application/json"},
        ) as r:
            if r.status_code != 200:
                log.warning("Groq returned %s: %s", r.status_code, r.text[:200])
                yield "The assistant is busy right now. " + _fallback(question)
                return
            # Groq's stream declares no charset, so requests would guess ISO-8859-1 and turn
            # every curly quote into "â". Read raw bytes and decode them as UTF-8 ourselves.
            for raw_bytes in r.iter_lines():
                raw = raw_bytes.decode("utf-8", errors="replace") if raw_bytes else ""
                if not raw or not raw.startswith("data:"):
                    continue
                data = raw[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    delta = json.loads(data)["choices"][0]["delta"].get("content")
                except (ValueError, KeyError, IndexError):
                    continue
                if delta:
                    yield _tidy(delta)
    except requests.RequestException as exc:
        log.warning("Groq request failed: %s", exc)
        yield "I couldn’t reach the assistant service. " + _fallback(question)
