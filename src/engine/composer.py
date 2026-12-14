"""Deterministic compose(category, merchant, trigger, customer?) pipeline."""

from __future__ import annotations

from typing import Any, Optional

from src.engine.category_rules import (
    DETERMINISTIC_SEED,
    greet_name,
    slug_of,
    strip_taboos,
    wants_code_mix,
)
from src.engine.prompt_builder import (
    digest_item,
    fact_pack,
    first_active_offer_title,
    num,
    pct,
    peer,
)

_ = DETERMINISTIC_SEED  # fixed seed contract; composer is heuristic (no RNG)


def _cta_yes(action: str) -> str:
    return f"Reply YES to {action}"


def _cta_open() -> str:
    return "open_ended"


def _send_as(trigger: dict[str, Any], customer: dict[str, Any] | None) -> str:
    if customer and str(trigger.get("scope")) == "customer":
        return "merchant_on_behalf"
    if customer and trigger.get("customer_id"):
        return "merchant_on_behalf"
    return "vera"


def _suppression(trigger: dict[str, Any], merchant: dict[str, Any]) -> str:
    return str(trigger.get("suppression_key") or f"{trigger.get('kind')}:{merchant.get('merchant_id')}")


def _template_params(*parts: Any) -> list[str]:
    out: list[str] = []
    for p in parts:
        if p is None:
            continue
        s = str(p).strip()
        if s:
            out.append(s)
    return out[:5]


def _place_tag(facts: dict[str, Any]) -> str:
    biz = facts.get("biz")
    loc = facts.get("locality") or facts.get("city")
    if biz and loc:
        return f" at {biz} ({loc})"
    if biz:
        return f" at {biz}"
    if loc:
        return f" in {loc}"
    return ""


def compose(
    category: dict[str, Any] | None,
    merchant: dict[str, Any],
    trigger: dict[str, Any],
    customer: dict[str, Any] | None = None,
) -> dict[str, Any]:
    slug = slug_of(category, merchant)
    mix = wants_code_mix(merchant, customer)
    who = greet_name(merchant, slug)
    facts = fact_pack(category, merchant, trigger, customer)
    kind = str(trigger.get("kind") or "generic")
    payload = trigger.get("payload") or {}
    body, cta, rationale, template = _dispatch(
        kind, slug, mix, who, facts, category, merchant, trigger, customer, payload
    )
    body = strip_taboos(body, slug)
    send_as = _send_as(trigger, customer)
    return {
        "body": body,
        "cta": cta,
        "send_as": send_as,
        "suppression_key": _suppression(trigger, merchant),
        "rationale": rationale,
        "template_name": template,
        "template_params": _template_params(who, facts.get("place"), facts.get("offer"), kind),
    }


def _dispatch(
    kind: str,
    slug: str,
    mix: bool,
    who: str,
    facts: dict[str, Any],
    category: dict[str, Any] | None,
    merchant: dict[str, Any],
    trigger: dict[str, Any],
    customer: dict[str, Any] | None,
    payload: dict[str, Any],
) -> tuple[str, str, str, str]:
    handlers = {
        "research_digest": _research,
        "regulation_change": _regulation,
        "recall_due": _recall,
        "perf_dip": _perf_dip,
        "renewal_due": _renewal,
        "festival_upcoming": _festival,
        "wedding_package_followup": _bridal,
        "curious_ask_due": _curious,
        "winback_eligible": _winback,
        "ipl_match_today": _ipl,
        "review_theme_emerged": _review_theme,
        "milestone_reached": _milestone,
        "active_planning_intent": _planning,
        "seasonal_perf_dip": _seasonal_dip,
        "customer_lapsed_hard": _lapsed_customer,
        "customer_lapsed_soft": _lapsed_customer,
        "trial_followup": _trial,
        "supply_alert": _supply,
        "chronic_refill_due": _refill,
        "category_seasonal": _cat_seasonal,
        "gbp_unverified": _unverified,
        "cde_opportunity": _cde,
        "competitor_opened": _competitor,
        "perf_spike": _perf_spike,
        "dormant_with_vera": _dormant,
        "appointment_tomorrow": _appt,
    }
    fn = handlers.get(kind, _generic)
    return fn(slug, mix, who, facts, category, merchant, trigger, customer, payload)


def _research(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    item = digest_item(category, payload.get("top_item_id")) or {}
    title = item.get("title") or facts.get("digest_title")
    source = item.get("source") or facts.get("digest_source")
    n = item.get("trial_n") or facts.get("digest_n")
    summary = item.get("summary") or facts.get("digest_summary") or ""
    ptag = _place_tag(facts)
    cohort = ""
    if facts.get("high_risk"):
        cohort = f" Directly relevant to your {num(facts['high_risk'])} high-risk adult patients{ptag}."
    elif ptag:
        cohort = f" Relevant for{ptag}."
    n_bit = f" {num(n)}-patient trial." if n else ""
    cite = f" ({source})" if source else ""
    hook = title or "New category digest item landed"
    if mix:
        body = (
            f"{who}, digest drop: {hook}{cite}.{n_bit}{cohort} "
            f"{summary[:180] if summary else ''} "
            "2-min abstract + patient WhatsApp draft ready hai — bheju? Reply YES."
        )
    else:
        body = (
            f"{who}, clinical digest: {hook}{cite}.{n_bit}{cohort} "
            f"{summary[:180] if summary else ''} "
            "Want the 2-min abstract and a ready-to-share patient note? Reply YES."
        )
    return (
        body.strip(),
        _cta_yes("pull the abstract + draft"),
        "Research digest grounded in category digest, trial stats, source, and merchant cohort.",
        "vera_research_digest_v1",
    )


def _regulation(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    item = digest_item(category, payload.get("top_item_id")) or {}
    deadline = payload.get("deadline_iso") or item.get("date")
    title = item.get("title") or "Regulation update in your category"
    source = item.get("source") or facts.get("digest_source") or ""
    summary = item.get("summary") or facts.get("digest_summary") or ""
    action = item.get("actionable") or "Audit your setup against the circular."
    ptag = _place_tag(facts)
    dl = f" Deadline: {deadline}." if deadline else ""
    src_bit = f" ({source})" if source else ""
    sum_bit = f" {summary[:140]}" if summary else ""

    if slug == "dentists":
        if mix:
            body = (
                f"{who}, compliance update{ptag} — {title}{src_bit}.{dl}{sum_bit} "
                f"{action} Audit risk se bachne ke liye 5-line clinic SOP checklist bheju? Reply YES."
            )
        else:
            body = (
                f"{who}, compliance update{ptag} — {title}{src_bit}.{dl}{sum_bit} "
                f"{action} Want the 5-line clinic SOP checklist before the deadline? Reply YES."
            )
    else:
        if mix:
            body = (
                f"{who}, compliance update{ptag} — {title}{src_bit}.{dl}{sum_bit} "
                f"{action} 1-page checklist bheju taaki setup ready rahe? Reply YES."
            )
        else:
            body = (
                f"{who}, regulation update{ptag} — {title}{src_bit}.{dl}{sum_bit} "
                f"{action} Want a 1-page checklist to stay compliant? Reply YES."
            )
    return (
        body,
        _cta_yes("send the SOP checklist"),
        "Regulation trigger grounds digest title, source, summary, deadline, clinic name, locality, and language pref.",
        "vera_compliance_v1",
    )


def _recall(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    name = facts.get("customer_name") or "there"
    last = payload.get("last_service_date") or facts.get("last_visit")
    due = payload.get("due_date")
    slots = payload.get("available_slots") or []
    slot_txt = ""
    if slots:
        labels = [s.get("label") for s in slots if s.get("label")]
        slot_txt = " Slots: " + " / ".join(labels[:2]) + "."
    offer = facts.get("offer")
    offer_bit = f" Active offer: {offer}." if offer else ""
    biz = facts.get("biz") or "the clinic"
    loc = facts.get("locality")
    biz_loc = f"{biz} ({loc})" if loc else biz
    if mix:
        body = (
            f"Hi {name}, {biz_loc} se reminder. Last visit {last}."
            f"{' 6-month recall due ' + due + '.' if due else ' Recall window open hai.'}"
            f"{slot_txt}{offer_bit} Pehla slot hold karne ke liye Reply YES."
        )
    else:
        body = (
            f"Hi {name}, {biz_loc} here. Last visit {last}."
            f"{' Recall due ' + due + '.' if due else ' Your recall window is open.'}"
            f"{slot_txt}{offer_bit} Reply YES to hold a slot before they fill up."
        )
    return body, _cta_yes("hold a slot"), "Customer recall uses last visit, due date, slots, locality, and catalog offer.", "vera_recall_v1"


def _perf_dip(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    metric = payload.get("metric") or "calls"
    delta = payload.get("delta_pct")
    if delta is None:
        delta = facts.get("calls_pct") if metric == "calls" else facts.get("views_pct")
    window = payload.get("window") or "7d"
    baseline = payload.get("vs_baseline")
    calls = facts.get("calls")
    views = facts.get("views")
    peer_ctr = facts.get("peer_ctr")
    offer = facts.get("offer")
    ptag = _place_tag(facts)
    extra = ""
    if metric == "calls" and calls is not None:
        extra = f" 30d calls now {num(calls)}."
    if metric == "views" and views is not None:
        extra = f" 30d views now {num(views)}."
    base = f" vs baseline {num(baseline)}." if baseline is not None else ""
    peer_bit = ""
    if peer_ctr is not None and facts.get("ctr") is not None:
        peer_bit = f" Your CTR {facts['ctr']} vs local peer avg {peer_ctr}."
    offer_bit = f" Fastest recovery lever: push {offer} on GBP." if offer else " Fastest recovery lever: a service+price post on GBP."
    if mix:
        body = (
            f"{who}{ptag}: {metric} {pct(delta)} in {window}.{extra}{base}{peer_bit}"
            f"{offer_bit} GBP post draft ready karu (aapko bas approve karna hai)? Reply YES."
        )
    else:
        body = (
            f"{who}{ptag}: {metric} {pct(delta)} in {window}.{extra}{base}{peer_bit}"
            f"{offer_bit} Want me to draft the GBP recovery post now? Reply YES."
        )
    return body, _cta_yes("draft the GBP post"), "Perf dip uses business name, locality, trigger delta, snapshot, and peer CTR.", "vera_perf_dip_v1"


def _renewal(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    days = payload.get("days_remaining")
    if days is None:
        days = facts.get("days_remaining")
    plan = payload.get("plan") or facts.get("plan")
    amount = payload.get("renewal_amount")
    amt = f" (₹{num(amount)})" if amount else ""
    ptag = _place_tag(facts)
    dip = facts.get("calls_pct")
    dip_bit = f" Calls already {pct(dip)} this week — listing visibility pauses if {plan or 'Pro'} lapses." if dip is not None else f" Listing posts pause if {plan or 'Pro'} lapses."
    if mix:
        body = (
            f"{who}{ptag}, {plan or 'Pro'} mein sirf {days} days bache hain{amt}.{dip_bit} "
            "1-tap renewal link bheju taaki posts aur offers live rahein? Reply YES."
        )
    else:
        body = (
            f"{who}{ptag}, {plan or 'Pro'} has {days} days left{amt}.{dip_bit} "
            "Want the 1-tap renewal link to keep your posts and offers live? Reply YES."
        )
    return body, _cta_yes("send the renewal link"), "Renewal uses business name, days remaining, plan, amount, and live dip.", "vera_renewal_v1"


def _festival(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    fest = payload.get("festival") or "the festival"
    date = payload.get("date")
    days = payload.get("days_until")
    offer = facts.get("offer")
    ptag = _place_tag(facts)
    when = f" ({date})" if date else ""
    until = f" — {days} days left" if days is not None else ""
    offer_bit = f" Lead with {offer}." if offer else " Lead with a clear service+price."
    if mix:
        body = (
            f"{who}{ptag}, {fest}{when}{until} — slots jaldi fill hote hain.{offer_bit} "
            "3-post GBP festival pack bheju (1 reply mein approve)? Reply YES."
        )
    else:
        body = (
            f"{who}{ptag}, {fest}{when}{until} — local slots book out early.{offer_bit} "
            "Want a 3-post GBP pack ready to approve in one tap? Reply YES."
        )
    return body, _cta_yes("draft the 3-post pack"), "Festival uses business name, locality, date/days, and merchant offer.", "vera_festival_v1"


def _bridal(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    name = facts.get("customer_name") or "there"
    wdate = payload.get("wedding_date") or ((customer or {}).get("preferences") or {}).get("wedding_date")
    trial = payload.get("trial_completed")
    days = payload.get("days_to_wedding")
    biz = facts.get("biz")
    nxt = payload.get("next_step_window_open")
    body = (
        f"Hi {name}, {biz} here. Bridal trial completed on {trial}. Wedding {wdate}"
        f"{' (' + str(days) + ' days out)' if days is not None else ''}. "
        f"Next prep window: {nxt or 'skin/hair prep'}. Reply YES to lock your slot."
    )
    return body, _cta_yes("lock a prep slot"), "Bridal follow-up uses wedding date, trial date, and next-step window.", "vera_bridal_v1"


def _curious(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    calls = facts.get("calls")
    views = facts.get("views")
    ptag = _place_tag(facts)
    loc = facts.get("locality") or "your area"
    stat = ""
    if calls is not None and views is not None:
        stat = f" This month{ptag}: {num(views)} views, {num(calls)} calls."
    body = (
        f"{who}, quick question — not a pitch.{stat} "
        f"Which single service is walking in most this week in {loc}? "
        "Reply with the service name and I'll map it against your GBP posts."
    )
    return body, _cta_open(), "Curious-ask uses business name, locality, and live views/calls.", "vera_curious_v1"


def _winback(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    days = payload.get("days_since_expiry") or ((merchant.get("subscription") or {}).get("days_since_expiry"))
    dip = payload.get("perf_dip_pct")
    lapsed = payload.get("lapsed_customers_added_since_expiry")
    ptag = _place_tag(facts)
    bits = []
    if days is not None:
        bits.append(f"Pro paused {days} days")
    if dip is not None:
        bits.append(f"calls {pct(dip)}")
    if lapsed is not None:
        bits.append(f"{num(lapsed)} extra lapsed customers since pause")
    proof = "; ".join(bits) if bits else f"{facts.get('biz')} listing is paused"
    body = (
        f"{who}{ptag}, quick heads-up — {proof}. Restarting posts takes 2 mins, not a sales call. "
        "Want a 7-day restart plan with one ready GBP post? Reply YES."
    )
    return body, _cta_yes("send the 7-day restart plan"), "Winback uses business name, expiry, dip, and lapsed counts.", "vera_winback_v1"


def _ipl(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    match = payload.get("match")
    venue = payload.get("venue")
    time = payload.get("match_time_iso")
    offer = facts.get("offer")
    ptag = _place_tag(facts)
    offer_bit = f" You already have {offer} live." if offer else ""
    body = (
        f"{who}{ptag}, {match} tonight at {venue} ({time})."
        f"{offer_bit} Want a match-night WhatsApp + GBP post ready before toss? Reply YES."
    )
    return body, _cta_yes("draft the match-night post"), "IPL uses business name, match, venue, time, and active offer.", "vera_ipl_v1"


def _review_theme(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    theme = payload.get("theme")
    n = payload.get("occurrences_30d")
    quote = payload.get("common_quote")
    trend = payload.get("trend")
    ptag = _place_tag(facts)
    q = f' Quote: "{quote}".' if quote else ""
    body = (
        f"{who}{ptag}, review pattern: '{theme}' appeared {num(n)} times in 30d ({trend}).{q} "
        "Want a 1-line GBP reply + ops note to protect your rating? Reply YES."
    )
    return body, _cta_yes("send the reply draft"), "Review theme uses business name, occurrence count, and quote.", "vera_review_theme_v1"


def _milestone(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    metric = payload.get("metric")
    now = payload.get("value_now")
    goal = payload.get("milestone_value")
    ptag = _place_tag(facts)
    body = (
        f"{who}{ptag}, {metric} hit {num(now)} — just short of {num(goal)}. "
        "A short 'thank you + photo' post converts the final few. Draft it now? Reply YES."
    )
    return body, _cta_yes("draft the thank-you post"), "Milestone uses business name, value_now, and milestone_value.", "vera_milestone_v1"


def _planning(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    topic = payload.get("intent_topic")
    last = payload.get("merchant_last_message")
    offer = facts.get("offer")
    ptag = _place_tag(facts)
    offer_bit = f" Anchored on {offer}." if offer else ""
    body = (
        f"{who}{ptag}, moving straight to action on {topic} (per your note: \"{last}\")."
        f"{offer_bit} Ready for the 1-page package to review and publish? Reply YES."
    )
    return body, _cta_yes("send the 1-page package"), "Planning honors merchant intent with business context.", "vera_planning_v1"


def _seasonal_dip(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    delta = payload.get("delta_pct")
    note = payload.get("season_note")
    metric = payload.get("metric") or "views"
    offer = facts.get("offer") or first_active_offer_title(merchant, category)
    ptag = _place_tag(facts)
    offer_bit = f" Counter with {offer} on weekday evenings." if offer else ""
    body = (
        f"{who}{ptag}, {metric} {pct(delta)} this week — expected seasonal shift ({note}), not a listing issue."
        f"{offer_bit} Want a 4-post seasonal recovery calendar? Reply YES."
    )
    return body, _cta_yes("send the recovery calendar"), "Seasonal dip names business, season note, and real delta.", "vera_seasonal_dip_v1"


def _lapsed_customer(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    name = facts.get("customer_name") or "there"
    days = payload.get("days_since_last_visit")
    focus = payload.get("previous_focus")
    biz = facts.get("biz")
    offer = facts.get("offer")
    offer_bit = f" {offer} is active this week." if offer else ""
    body = (
        f"Hi {name}, {biz} here. It's been {num(days)} days"
        f"{' since your ' + focus + ' session' if focus else ''}.{offer_bit} "
        "Reply YES to hold a restart slot this week."
    )
    return body, _cta_yes("hold a restart slot"), "Lapsed customer uses days since visit, prior focus, and active offer.", "vera_lapsed_cx_v1"


def _trial(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    name = facts.get("customer_name") or "there"
    trial = payload.get("trial_date")
    opts = payload.get("next_session_options") or []
    label = opts[0].get("label") if opts else None
    biz = facts.get("biz")
    slot = f" Next available slot: {label}." if label else ""
    body = (
        f"Hi {name}, {biz} here. Following up on your trial on {trial}.{slot} "
        "Reply YES to lock that slot."
    )
    return body, _cta_yes("book the listed slot"), "Trial follow-up uses trial date and listed session option.", "vera_trial_v1"


def _supply(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    mol = payload.get("molecule")
    batches = payload.get("affected_batches") or []
    mfr = payload.get("manufacturer")
    alert = payload.get("alert_id")
    ptag = _place_tag(facts)
    batch_txt = ", ".join(str(b) for b in batches[:4])
    body = (
        f"{who}{ptag}, urgent supply alert {alert}: {mol} batches {batch_txt} ({mfr}). "
        "Quarantine shelf stock immediately. Want a patient recall SMS template for recent buyers? Reply YES."
    )
    return body, _cta_yes("send the customer SMS template"), "Supply alert quotes business, molecule, batches, and manufacturer.", "vera_supply_v1"


def _refill(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    name = facts.get("customer_name") or "there"
    mols = payload.get("molecule_list") or []
    last = payload.get("last_refill")
    out = payload.get("stock_runs_out_iso")
    biz = facts.get("biz")
    mol_txt = ", ".join(str(m) for m in mols)
    body = (
        f"Hi {name}, {biz} here. Refill due for {mol_txt} (last refill {last}; runs out {out}). "
        "We can dispatch to your saved address today. Reply YES to confirm."
    )
    return body, _cta_yes("dispatch the refill"), "Chronic refill uses molecule list, last refill, and stock-out date.", "vera_refill_v1"


def _cat_seasonal(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    season = payload.get("season")
    trends = payload.get("trends") or []
    ptag = _place_tag(facts)
    t = "; ".join(str(x) for x in trends[:4])
    body = (
        f"{who}{ptag}, {season} demand signal: {t}. "
        "Want a 6-line front-facing planogram note for this week? Reply YES."
    )
    return body, _cta_yes("send the planogram note"), "Seasonal category uses business context and listed trend strings.", "vera_cat_seasonal_v1"


def _unverified(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    path = payload.get("verification_path")
    uplift = payload.get("estimated_uplift_pct")
    views = facts.get("views")
    ptag = _place_tag(facts)
    view_bit = f" You're already getting {num(views)} views/30d unverified." if views is not None else ""
    up = f" Verified listings see ~{pct(uplift)} more actions." if uplift is not None else ""
    body = (
        f"{who}{ptag}, GBP is still unverified ({path}).{view_bit}{up} "
        "Want me to initiate verification and send the exact steps? Reply YES."
    )
    return body, _cta_yes("start verification"), "Unverified GBP uses business name, path, uplift, and views.", "vera_gbp_v1"


def _cde(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    item = digest_item(category, payload.get("digest_item_id")) or {}
    title = item.get("title") or "CDE session"
    date = item.get("date")
    credits = payload.get("credits") or item.get("credits")
    fee = payload.get("fee")
    src = item.get("source") or ""
    ptag = _place_tag(facts)
    body = (
        f"{who}{ptag}, CDE alert: {title} on {date} ({num(credits)} credits, fee: {fee}, {src}). "
        "Want a calendar hold + direct registration link? Reply YES."
    )
    return body, _cta_yes("send the registration line"), "CDE uses business context and digest item title/date/credits.", "vera_cde_v1"


def _competitor(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    name = payload.get("competitor_name")
    km = payload.get("distance_km")
    their = payload.get("their_offer")
    opened = payload.get("opened_date")
    ours = facts.get("offer")
    ptag = _place_tag(facts)
    ours_bit = f" You already have {ours} live." if ours else ""
    body = (
        f"{who}{ptag}, {name} opened {km} km away on {opened} promoting {their}.{ours_bit} "
        "No price war — want a GBP post highlighting your verified offer and wait-time? Reply YES."
    )
    return body, _cta_yes("draft the comparison-safe post"), "Competitor uses business context, competitor distance, offer, and date.", "vera_competitor_v1"


def _perf_spike(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    metric = payload.get("metric") or "calls"
    delta = payload.get("delta_pct")
    driver = payload.get("likely_driver")
    vs = payload.get("vs_baseline")
    ptag = _place_tag(facts)
    body = (
        f"{who}{ptag}, {metric} surged {pct(delta)} in {payload.get('window') or '7d'}"
        f"{' vs baseline ' + str(vs) if vs is not None else ''}."
        f"{' Driver: ' + str(driver) + '.' if driver else ''} "
        "Want one follow-up GBP post to capture this momentum? Reply YES."
    )
    return body, _cta_yes("draft the follow-up post"), "Spike uses business context, delta, baseline, and stated driver.", "vera_perf_spike_v1"


def _dormant(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    days = payload.get("days_since_last_merchant_message")
    topic = payload.get("last_topic")
    ptag = _place_tag(facts)
    offer = facts.get("offer")
    offer_bit = f" Relaunching {offer} is ready." if offer else ""
    body = (
        f"{who}{ptag}, {num(days)} days quiet since {topic}.{offer_bit} "
        "Want one ready-to-publish GBP post draft (zero follow-up spam)? Reply YES."
    )
    return body, _cta_yes("send one post draft"), "Dormancy uses business context, days-since, and last topic.", "vera_dormant_v1"


def _appt(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    name = facts.get("customer_name") or "there"
    when = payload.get("slot_label") or payload.get("iso") or payload.get("appointment_iso")
    biz = facts.get("biz")
    body = (
        f"Hi {name}, reminder from {biz}: your appointment is scheduled for {when}. Reply YES to confirm."
    )
    return body, _cta_yes("confirm the appointment"), "Appointment reminder uses customer name, business, and slot.", "vera_appt_v1"


def _generic(slug, mix, who, facts, category, merchant, trigger, customer, payload):
    """Fallback: quote whatever facts exist; never invent search volumes or prices."""
    kind = trigger.get("kind")
    ptag = _place_tag(facts)
    offer = facts.get("offer")
    views = facts.get("views")
    calls = facts.get("calls")
    payload_bits = []
    for k, v in list(payload.items())[:6]:
        if v is None or (v is True and k == "placeholder"):
            continue
        payload_bits.append(f"{k}={v}")
    perf_bit = ""
    if views is not None or calls is not None:
        perf_bit = f" Snapshot: {num(views)} views, {num(calls)} calls."
    offer_bit = f" Active offer: {offer}." if offer else ""
    extra = (" " + "; ".join(str(x) for x in payload_bits[:4]) + ".") if payload_bits else ""
    body = (
        f"{who}{ptag} ({kind}):{perf_bit}{offer_bit}{extra} "
        "Want me to draft the next action from this signal? Reply YES."
    )
    return body, _cta_yes("draft the next action"), "Generic path quotes business, trigger payload, and merchant snapshot.", "vera_generic_v1"