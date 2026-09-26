
from __future__ import annotations
import re
from typing import Any

AUTO_REPLY_PATTERNS = [
    r"thank you for contacting", r"thanks for contacting", r"automated (assistant|message|reply)",
    r"we(?:'|’)ll get back", r"will get back to you", r"business hours", r"leave (?:a )?message",
    r"aapki jaankari ke liye", r"hamari team tak", r"currently unavailable"
]
STOP_PATTERNS = [r"\bstop\b", r"not interested", r"don't message", r"do not message", r"unsubscribe", r"no thanks"]
YES_PATTERNS = [r"^\s*(yes|yeah|yep|ok|okay|sure|haan|ha|done|please do|go ahead)\b", r"\binterested\b"]

def _name(merchant: dict) -> str:
    ident = merchant.get("identity", {})
    return ident.get("owner_first_name") or ident.get("name") or "there"

def _merchant_name(merchant: dict) -> str:
    return merchant.get("identity", {}).get("name") or "your business"

def _locality(merchant: dict) -> str:
    i = merchant.get("identity", {})
    return i.get("locality") or i.get("city") or ""

def _pct(v):
    try:
        return f"{abs(float(v))*100:.0f}%"
    except Exception:
        return None

def _money_offer(merchant: dict, category: dict) -> str | None:
    for offer in merchant.get("offers", []):
        if offer.get("status") == "active" and offer.get("title"):
            return offer["title"]
    for offer in category.get("offer_catalog", []):
        if offer.get("title"):
            return offer["title"]
    return None

def _find_digest(category: dict, trigger: dict) -> dict | None:
    p = trigger.get("payload", {})
    wanted = p.get("top_item_id")
    items = category.get("digest", [])
    if wanted:
        for item in items:
            if item.get("id") == wanted:
                return item
    top = p.get("top_item")
    if isinstance(top, dict):
        return top
    return items[0] if items else None

def _customer_name(customer: dict | None) -> str:
    return (customer or {}).get("identity", {}).get("name") or "there"

def compose(category: dict, merchant: dict, trigger: dict, customer: dict | None = None) -> dict[str, Any]:
    kind = (trigger.get("kind") or "").lower()
    payload = trigger.get("payload", {})
    scope = trigger.get("scope", "merchant")
    person = _name(merchant)
    locality = _locality(merchant)
    perf = merchant.get("performance", {})
    signals = merchant.get("signals", [])
    offer = _money_offer(merchant, category)
    suppression = trigger.get("suppression_key") or f"{kind}:{merchant.get('merchant_id','unknown')}"
    send_as = "merchant_on_behalf" if scope == "customer" or customer else "vera"
    cta = "YES/STOP"
    rationale = ""

    # Customer-facing flows
    if send_as == "merchant_on_behalf" and customer:
        cname = _customer_name(customer)
        services = customer.get("relationship", {}).get("services_received", [])
        last_service = services[-1] if services else "your last visit"
        pref = customer.get("preferences", {}).get("preferred_slots")
        if "appointment" in kind:
            when = payload.get("appointment_time") or payload.get("appointment_at") or payload.get("date") or "tomorrow"
            body = f"Hi {cname}, a quick reminder from {_merchant_name(merchant)} about your appointment {when}."
            if pref: body += f" Your usual preference is {pref}."
            body += " Reply YES to confirm or STOP to opt out."
            rationale = "Appointment reminder grounded in the supplied booking/customer preference context."
        else:
            body = f"Hi {cname}, {_merchant_name(merchant)} here. It may be time to follow up after {last_service}."
            if pref: body += f" We can keep your usual {pref} preference in mind."
            body += " Want us to share available options? Reply YES or STOP."
            rationale = "Customer recall uses only supplied relationship and preference data, with a single consent-friendly CTA."
        return {"body": body, "cta": cta, "send_as": send_as, "suppression_key": suppression, "rationale": rationale}

    # Merchant-facing flows
    if "research" in kind or "digest" in kind:
        item = _find_digest(category, trigger)
        if item:
            title = item.get("title", "a new category update")
            source = item.get("source")
            body = f"{person}, one update worth a look: {title}."
            if source: body += f" Source: {source}."
            body += " Want me to turn this into a short customer-ready WhatsApp?"
            cta = "open_ended"
            rationale = "Uses the supplied research trigger and source, then offers one low-effort next step."
        else:
            body = f"{person}, there is a new {category.get('slug','category')} update in your feed. Want a short customer-ready summary?"
            cta = "open_ended"
            rationale = "Research trigger handled conservatively because no detailed digest item was supplied."
    elif "perf_dip" in kind or "performance_dip" in kind:
        d7 = perf.get("delta_7d", {})
        calls = d7.get("calls_pct")
        views = d7.get("views_pct")
        metric, change = ("calls", calls) if calls is not None and float(calls) < 0 else ("views", views)
        fact = f"{metric} are down {_pct(change)} in the last 7 days" if change is not None and float(change) < 0 else "your recent performance has softened"
        body = f"{person}, {fact}."
        if offer: body += f" You already have {offer} — want me to draft one focused recovery message around it?"
        else: body += " Want me to draft one focused recovery message using your current profile?"
        rationale = "Performance intervention anchors on the merchant's supplied metric and reuses an existing offer when available."
    elif "perf_spike" in kind or "performance_spike" in kind:
        d7 = perf.get("delta_7d", {})
        views = d7.get("views_pct")
        fact = f"views are up {_pct(views)} in the last 7 days" if views is not None and float(views) > 0 else "your recent visibility is improving"
        body = f"{person}, {fact}."
        body += f" Want me to build on that momentum{(' in ' + locality) if locality else ''} with one timely post?"
        rationale = "Positive performance trigger is acknowledged with a verifiable merchant metric and one next action."
    elif "milestone" in kind:
        milestone = payload.get("milestone") or payload.get("value") or payload.get("message")
        body = f"{person}, {milestone or 'you just hit a new business milestone'}."
        body += " Want me to turn it into a customer-facing post?"
        rationale = "Milestone trigger is converted into a simple social-proof action without inventing extra numbers."
    elif "festival" in kind or "seasonal" in kind:
        event = payload.get("festival") or payload.get("event") or payload.get("name") or "the upcoming occasion"
        body = f"{person}, {event} is coming up."
        if offer: body += f" Your existing {offer} gives us something concrete to lead with."
        body += " Want me to draft a timely campaign?"
        rationale = "Uses the supplied event and an existing merchant/category offer instead of inventing a discount."
    elif "weather" in kind:
        temp = payload.get("temperature_c") or payload.get("temperature")
        condition = payload.get("condition") or payload.get("headline") or "today's weather"
        anchor = f"{temp}°C" if temp is not None else condition
        body = f"{person}, {anchor} could change customer demand today."
        body += " Want me to draft one relevant same-day message using your current offer?" if offer else " Want me to draft one relevant same-day message?"
        rationale = "Weather trigger is used as the why-now anchor without making unsupported demand claims."
    elif "review_theme" in kind:
        theme = payload.get("theme") or payload.get("top_theme") or "a repeated review theme"
        count = payload.get("count")
        prefix = f"{count} recent reviews mention {theme}" if count else f"Recent reviews repeatedly mention {theme}"
        body = f"{person}, {prefix}. Want me to draft a response + one operational follow-up?"
        rationale = "Review theme is surfaced as actionable feedback with one clear next step."
    elif "competitor" in kind:
        distance = payload.get("distance_km")
        anchor = f"A new competitor appeared {distance} km away" if distance is not None else "A new nearby competitor signal appeared"
        body = f"{person}, {anchor}."
        body += f" Want me to sharpen {_merchant_name(merchant)}'s profile around what you already offer?"
        rationale = "Competitor trigger is acknowledged without inventing a competitor identity or unsupported claims."
    elif "dormant" in kind or "scheduled_recurring" in kind:
        useful_signal = next((s for s in signals if isinstance(s, str)), None)
        body = f"{person}, quick idea for {_merchant_name(merchant)}"
        if useful_signal: body += f" — I noticed {useful_signal.replace('_',' ')}."
        body += " Want one specific action you can use this week?"
        cta = "open_ended"
        rationale = "Re-engagement uses an existing merchant signal and curiosity rather than a generic discount."
    else:
        # Generic but grounded fallback
        fact = None
        if perf.get("views") is not None:
            fact = f"{perf['views']} profile views in the current {perf.get('window_days',30)}-day window"
        body = f"{person}, "
        body += f"I noticed {fact}. " if fact else f"I reviewed {_merchant_name(merchant)}'s current context. "
        if offer:
            body += f"You already have {offer}. Want me to suggest the single best next message for this trigger?"
        else:
            body += "Want me to suggest the single best next action for this trigger?"
        rationale = "Fallback remains grounded in supplied merchant context and avoids fabricated facts."

    return {"body": body, "cta": cta, "send_as": send_as, "suppression_key": suppression, "rationale": rationale}

def is_auto_reply(message: str) -> bool:
    m = message.lower().strip()
    return any(re.search(p, m) for p in AUTO_REPLY_PATTERNS)

def respond(message: str, conversation: dict, merchant: dict) -> dict:
    m = message.strip()
    low = m.lower()
    if any(re.search(p, low) for p in STOP_PATTERNS):
        return {"action": "end", "rationale": "Merchant/customer explicitly declined or opted out."}
    if is_auto_reply(m):
        count = conversation.get("auto_reply_count", 0) + 1
        conversation["auto_reply_count"] = count
        if count >= 2:
            return {"action": "end", "rationale": "Repeated automated reply detected; ending to avoid bot-to-bot loops."}
        return {"action": "wait", "wait_seconds": 1800, "rationale": "Likely WhatsApp Business auto-reply detected; backing off instead of burning turns."}
    if any(re.search(p, low) for p in YES_PATTERNS):
        prior = conversation.get("last_body", "")
        return {
            "action": "send",
            "body": "Great — I’ll continue with the option you accepted. I’ll keep it based only on the business details already shared here. If you want a different direction, tell me what to change.",
            "cta": "open_ended",
            "rationale": "Merchant accepted the prior proposal; preserve intent and continue instead of re-qualifying."
        }
    if "?" in m or any(w in low for w in ["how", "what", "why", "when", "price", "cost"]):
        return {
            "action": "send",
            "body": "I can help with that. I’ll use the business context already available and avoid guessing any missing detail. Which part would you like me to handle first?",
            "cta": "open_ended",
            "rationale": "Curveball/question detected; answer conservatively and preserve the current conversation."
        }
    return {
        "action": "send",
        "body": "Got it. I’ll keep this tied to the current request. Reply YES if you want me to proceed, or STOP if you’d rather end here.",
        "cta": "YES/STOP",
        "rationale": "Ambiguous reply handled with a low-friction clarification rather than changing intent."
    }
