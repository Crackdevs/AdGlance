"""Participant-only enrollment and two public, aggregate directory formats.
There is no outbound publishing, third-party tracking or wallet integration here.
"""

import hashlib
from html import escape
import json
import re
import time
from urllib.parse import urlsplit
import xml.etree.ElementTree as xml

from jobs import check

SOURCES = ("direct", "community", "directory", "newsletter", "meetup")
CHANNEL_LABELS = {
    "direct": "Direct",
    "community": "Community",
    "directory": "Research directory",
    "newsletter": "Newsletter",
    "meetup": "Meetup",
}
MAX_SIGNUPS = 50


def https_origin(text):
    parts = urlsplit(text)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.netloc != parts.hostname
        or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", parts.hostname)
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        raise ValueError("Supply only the participant site's HTTPS origin.")
    return "https://" + parts.hostname


def init_recruitment(db):
    db.execute("""CREATE TABLE IF NOT EXISTS enrollment(
        member TEXT PRIMARY KEY, source TEXT NOT NULL, created REAL NOT NULL)""")


def enrollment(db, member, source):
    check(isinstance(source, str) and source in SOURCES, "Choose a valid referral channel.")
    if db.execute("SELECT 1 FROM enrollment WHERE member=?", (member,)).fetchone():
        return
    check(
        db.execute("SELECT count(*) FROM enrollment").fetchone()[0] < MAX_SIGNUPS,
        "This small pilot has filled its available signup places.",
        409,
    )
    db.execute("INSERT INTO enrollment VALUES (?,?,?)", (member, source, time.time()))


def counts(jobs):
    # Operator-only output. No profile details, addresses or individual identifiers.
    with jobs.lock:
        active = jobs._members()
        rows = jobs._sessions()
        origins = dict(jobs.db.execute("SELECT member,source FROM enrollment"))
        report = []
        for source in SOURCES:
            group = {m for m, channel in origins.items() if channel == source and m in active}
            if not group:
                continue
            submitted = {
                j["reviewer"] for j in rows if j["reviewer"] in group and j.get("original")
            }
            settled = {
                j["reviewer"]
                for j in rows
                if j["reviewer"] in group and j.get("personal") and j["state"] == "paid"
            }
            report.append(
                dict(
                    source=CHANNEL_LABELS[source],
                    enrolled=len(group),
                    completed=len(submitted),
                    fiberOptIn=sum(bool(active[m].get("fiber")) for m in group),
                    settled=len(settled),
                )
            )
        return report


def listings(jobs, origin):
    # Only publish broad categories. Do not disclose a campaign name, targeting combination,
    # creative, applicant counts, answers, internal ID, member or acceptance ticket.
    categories = {}
    with jobs.lock:
        current = jobs.dispatch()
        for (raw,) in jobs.db.execute("SELECT info FROM studies"):
            study = json.loads(raw)
            if (
                not study.get("directory")
                or not study.get("automatic")
                or study.get("partners")
                or study["closed"]
            ):
                continue
            route = current.get(study["id"], {})
            if route.get("status") not in {"waiting", "inviting", "collecting"} or not route.get(
                "uncovered"
            ):
                continue
            paid = study["paid"]
            if paid and not jobs.routed():
                continue
            category = study["target"]["topic"] or "General"
            prefix = "fiber" if paid else "volunteer"
            code = hashlib.sha256((prefix + category).encode()).hexdigest()[:16]
            category_label = category + " · five-second ad research"
            terms = (
                "1 test CKB per completion, no cash value. Requires an independent receiver on this private Fiber devnet."
                if paid
                else "Volunteer study. No payment."
            )
            categories[code] = dict(
                id=code,
                title=category_label,
                category=category,
                terms=terms,
                requiresFiber=paid,
                join=origin + "/?via=directory",
                ageMinimum=18,
            )
    with jobs.lock:
        accepting = jobs.db.execute("SELECT count(*) FROM enrollment").fetchone()[0] < MAX_SIGNUPS
    return dict(
        program="AdGlance volunteer panel",
        signup=origin + "/?via=directory",
        accepting=accepting,
        terms="Adults only. Joining does not guarantee a study. No cash rewards.",
        studies=list(categories.values()) if accepting else [],
    )


def rss(directory):
    feed = xml.Element("rss", version="2.0")
    channel = xml.SubElement(feed, "channel")
    for key, value in [
        ("title", directory["program"]),
        ("link", directory["signup"]),
        ("description", directory["terms"]),
    ]:
        xml.SubElement(channel, key).text = value
    for role in directory["studies"]:
        item = xml.SubElement(channel, "item")
        xml.SubElement(item, "title").text = role["title"]
        xml.SubElement(item, "description").text = role["terms"] + " " + directory["terms"]
        xml.SubElement(item, "link").text = role["join"]
        xml.SubElement(item, "guid", isPermaLink="false").text = "ag-" + role["id"]
    return xml.tostring(feed, encoding="utf-8", xml_declaration=True)


def publisher_card(directory):
    """This card is the only frameable document. No scripts, identifiers or personal data."""
    openings = directory["studies"]
    if not directory["accepting"]:
        title = "The pilot is full"
        body = "Thanks for your interest. We’ve paused enrollment while we run the current studies."
        action = ""
    else:
        title = "What sticks after five seconds?"
        body = "Tell a team what you remember about an ad. Join the volunteer panel for future studies."
        if openings:
            topics = sorted({s["category"] for s in openings if s["category"] != "General"})
            if len(topics) == 1 and all(s["category"] != "General" for s in openings):
                title = topics[0] + " research"
            body = "See an ad for five seconds. Tell the team what you remember. Matching is based on your profile."
            if all(s["requiresFiber"] for s in openings):
                body = "A five-second ad test. Requires a connected Fiber devnet receiver. 1 test CKB per response."
        action = '<a href="/?via=community" target="_blank" rel="noopener noreferrer">Join the panel <span>↗</span></a>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>AdGlance volunteer panel</title>
<style>
@font-face{{font-family:Display;src:url(/fonts/bricolage-latin.woff2)}}@font-face{{font-family:Text;src:url(/fonts/geist-latin.woff2)}}
*{{box-sizing:border-box}}body{{margin:0;color:#101933;font:15px/1.43 Text,Arial,sans-serif}}
main{{border-radius:20px;padding:21px;background:#f1f5ff;border:1px solid #dce4ff}}
header,a{{display:flex;align-items:center;gap:7px;font:750 20px Display,Arial,sans-serif;letter-spacing:-.6px}}
img{{width:31px}}header small{{margin-left:auto;color:#314f96;font:600 12px Text,Arial,sans-serif;letter-spacing:0}}
h1{{font:750 27px/1.04 Display,Arial,sans-serif;margin:19px 0 10px;letter-spacing:-.8px}}
p{{margin:0 0 12px;color:#364368}}footer{{font-size:12px;color:#445178}}
a{{margin-top:16px;justify-content:space-between;background:#294df5;color:white;text-decoration:none;border-radius:12px;padding:12px 16px;font:650 15px Text,Arial,sans-serif;letter-spacing:0}}a:hover{{background:#173bcc}}
</style></head><body><main><header><img src="/mark.svg" alt="">AdGlance<small>18+ · 1 min</small></header>
<h1>{escape(title)}</h1><p>{escape(body)}</p><footer>Voluntary · No cash rewards · Tests depend on eligibility</footer>
{action}</main></body></html>""".encode("utf8")
