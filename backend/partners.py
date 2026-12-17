"""Publisher placements, consented attribution and aggregate, browser-scoped reports."""

import json
import re
import secrets
from html import escape
from jobs import check, line, DONE
from shares import Shares, AMOUNTS


class Partners(Shares):
    def init_partners(self):
        self.partner_lab = False
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS publishers(
              code TEXT PRIMARY KEY, owner TEXT NOT NULL, creator TEXT NOT NULL,
              name TEXT NOT NULL, active INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS origins(
              member TEXT PRIMARY KEY, publisher TEXT NOT NULL REFERENCES publishers(code));
            CREATE INDEX IF NOT EXISTS origins_publisher ON origins(publisher);
        """)

    def publisher(self, code, active=False):
        check(isinstance(code, str) and re.fullmatch("[a-f0-9]{24}", code), "Invalid placement.")
        row = self.db.execute(
            "SELECT name,active,creator FROM publishers WHERE code=?", (code,)
        ).fetchone()
        check(row, "This placement is unavailable.", 404)
        check(not active or row[1], "This placement is paused.", 409)
        return row

    def attribute(self, member, code, consent):
        _, _, creator = self.publisher(code, True)
        check(consent is True, "Confirm the partner referral before joining.")
        check(
            member != creator,
            "Open the card in a separate participant profile. Self-referrals are excluded.",
            409,
        )
        check(
            not self.db.execute("SELECT 1 FROM members WHERE member=?", (member,)).fetchone(),
            "Existing profiles keep their original signup source.",
            409,
        )
        self.db.execute("INSERT INTO origins VALUES(?,?)", (member, code))

    def partner_map(self):
        return dict(
            self.db.execute("""SELECT member,publisher FROM origins JOIN publishers
            ON publisher=code WHERE active=1""")
        )

    def placements(self, owner, creator, action=None, body=None):
        with self.lock:
            if action:
                with self.db:
                    if action == "create":
                        name = line(body.get("name"), 48)
                        check(
                            "\n" not in name and "<" not in name and ">" not in name,
                            "Use a short publication name.",
                        )
                        names = [
                            n.casefold()
                            for (n,) in self.db.execute(
                                "SELECT name FROM publishers WHERE owner=?", (owner,)
                            )
                        ]
                        check(
                            len(names) < 20 and name.casefold() not in names,
                            "Choose a unique name. Limit 20 placements.",
                        )
                        self.db.execute(
                            "INSERT INTO publishers VALUES(?,?,?,?,1)",
                            (secrets.token_hex(12), owner, creator, name),
                        )
                    else:
                        check(
                            action == "switch"
                            and type(body.get("active")) is bool
                            and isinstance(body.get("code"), str),
                            "Choose a placement and its status.",
                        )
                        match = self.db.execute(
                            "UPDATE publishers SET active=? WHERE code=? AND owner=?",
                            (body["active"], body["code"], owner),
                        )
                        check(match.rowcount, "Placement unavailable.", 404)
                self.wakeup.set()
            active = self._members()
            jobs = [j for j in self.rows() if j.get("publisher")]
            cards = []
            for code, name, on in self.db.execute(
                "SELECT code,name,active FROM publishers WHERE owner=? ORDER BY rowid DESC",
                (owner,),
            ):
                joined = sum(
                    m in active
                    for (m,) in self.db.execute(
                        "SELECT member FROM origins WHERE publisher=?", (code,)
                    )
                )
                work = [j for j in jobs if j["publisher"] == code]
                credited = [
                    {
                        k: v
                        for k, v in self.public_share(j["parts"][1]).items()
                        if k in ("amount", "reference", "verifiedAt", "status")
                    }
                    for j in work
                    if j.get("parts") and j["parts"][1]["phase"] == "paid"
                ]
                cards.append(
                    dict(
                        code=code,
                        name=name,
                        active=bool(on),
                        joined=joined,
                        completed=sum(j["state"] in {"returned", "paid"} for j in work),
                        inProgress=sum(j["phase"] not in DONE for j in work),
                        pending=sum(
                            bool(
                                j.get("original")
                                and j.get("parts")
                                and j["parts"][1]["phase"] != "paid"
                            )
                            for j in work
                        ),
                        earned=len(credited) * AMOUNTS[1],
                        receipts=credited,
                    )
                )
            return dict(placements=cards)

    def partner_card(self, code, origin):
        """Anonymous, script-free placement. No cookies, ad, campaign ID or private profile data."""
        with self.lock:
            name, on, _ = self.publisher(code)
            topics = set()
            if on:
                current = self.dispatch()
                for (raw,) in self.db.execute("SELECT info FROM studies"):
                    s = json.loads(raw)
                    d = current.get(s["id"])
                    if (
                        s.get("partners")
                        and d
                        and d["status"] in {"waiting", "inviting", "collecting"}
                        and d["uncovered"]
                        and (not origin or s.get("directory"))
                    ):
                        topics.add(s["target"]["topic"] or "General")
            title = (
                "Share your first impression"
                if not topics
                else (
                    next(iter(topics)) + " research"
                    if len(topics) == 1
                    else "New ad tests available"
                )
            )
            if not on:
                title = "Signups paused"
            link = (origin or "") + "/?via=community#partner/" + code
            action = (
                f'<a href="{escape(link)}" target="_blank" rel="noopener noreferrer">Join the panel ↗</a>'
                if on
                else ""
            )
            text = (
                "See an ad for five seconds. Tell us what stuck. Join once for matching tests."
                if on
                else "This community is taking a break. Please check back later."
            )
            return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AdGlance partner</title><style>
@font-face{{font-family:D;src:url(/fonts/bricolage-latin.woff2)}}@font-face{{font-family:B;src:url(/fonts/jakarta-latin.woff2)}}
*{{box-sizing:border-box}}body{{margin:0;color:#101632;font:500 14px/1.45 B,Arial,sans-serif}}
main{{background:#fff;border:1px solid #dae1f4;border-radius:20px;padding:20px;overflow-wrap:anywhere}}
header,a{{display:flex;align-items:center;gap:7px;font:750 20px D,Arial;letter-spacing:-.04em}}
img{{width:31px}}header small{{margin-left:auto;font:600 12px B,Arial;letter-spacing:0;color:#475470}}
h1{{font:680 26px/1.07 D,Arial;letter-spacing:-.035em;margin:15px 0 8px}}p{{margin:0 0 13px;color:#44506d}}
a{{font:700 14px B,Arial;justify-content:center;letter-spacing:0;border-radius:40px;background:#284bf5;color:white;text-decoration:none;padding:12px}}
footer{{margin-top:12px;font-size:12px;color:#475470}}
</style><main><header><img alt="" src="/mark.svg">AdGlance<small>18+ · 1 min</small></header>
<h1>{escape(title)}</h1><p>{text}</p>{action}<footer>Via {escape(name)} · Voluntary · No cash value. This partner may receive test CKB on completion.</footer></main></html>""".encode(
                "utf8"
            )
