"""Local opt-in panel. All seat decisions run under the existing single-server lock."""

import json
import secrets
import time
from jobs import check, DONE, iso, line, SHANNONS
from dispatch import Dispatch
from recruitment import init_recruitment, enrollment

AGES = ("18–24", "25–34", "35–44", "45–54", "55+")
GENDERS = ("Woman", "Man", "Nonbinary")
TOPICS = (
    "Food & drink",
    "Skincare & beauty",
    "Clothing & shoes",
    "Travel & transport",
    "Sports & fitness",
    "Gaming",
    "Developer tools",
    "Crypto wallets",
)
VALID_FOR = 30 * 24 * 3600


def criteria(data, member=False):
    topic = "topics" if member else "topic"
    check(
        isinstance(data, dict) and set(data) == {"city", "age", "gender", topic},
        "Check the profile fields.",
    )
    check(isinstance(data["city"], str), "Enter your city.")
    city = " ".join(data["city"].split())
    if city:
        city = line(city, 50)
    check(data["age"] in AGES or (not member and data["age"] == ""), "Choose an adult age group.")
    check(data["gender"] in GENDERS or data["gender"] == "", "Choose an available gender.")
    values = data[topic]
    if member:
        check(
            isinstance(values, list)
            and len(values) <= len(TOPICS)
            and all(x in TOPICS for x in values)
            and len(values) == len(set(values)),
            "Check your product categories.",
        )
    else:
        check(values in TOPICS or values == "", "Choose an available product category.")
    return {**data, "city": city}


def matches(profile, target):
    return all(
        not target[k] or profile[k].casefold() == target[k].casefold()
        for k in ("city", "age", "gender")
    ) and (not target["topic"] or target["topic"] in profile["topics"])


def audience(target):
    return (
        " · ".join(
            x for x in (target["topic"], target["city"], target["age"], target["gender"]) if x
        )
        or "All adults"
    )


class Panel(Dispatch):
    def init_panel(self):
        self.init_dispatch()
        self.directory_enabled = False
        init_recruitment(self.db)
        self.db.execute("""CREATE TABLE IF NOT EXISTS members(
            member TEXT PRIMARY KEY, profile TEXT NOT NULL, updated REAL NOT NULL)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS sources(
            code TEXT PRIMARY KEY, study TEXT NOT NULL, name TEXT NOT NULL)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS referrals(
            member TEXT PRIMARY KEY, code TEXT NOT NULL)""")

    def source(self, study, body):
        check(study.get("target") and not study["closed"], "Choose an open panel test.", 409)
        name = line(body.get("name"), 48)
        names = [
            r[0].casefold()
            for r in self.db.execute("SELECT name FROM sources WHERE study=?", (study["id"],))
        ]
        check(
            name.casefold() not in names and len(names) < 20,
            "Use a unique group name. Limit 20 groups per test.",
        )
        with self.db:
            self.db.execute(
                "INSERT INTO sources VALUES(?,?,?)", (secrets.token_urlsafe(24), study["id"], name)
            )
        return {"ok": True}

    def sources(self, study, rows):
        active = self._members()
        result = []
        for code, name in self.db.execute(
            "SELECT code,name FROM sources WHERE study=? ORDER BY rowid", (study["id"],)
        ):
            referrals = {
                r[0] for r in self.db.execute("SELECT member FROM referrals WHERE code=?", (code,))
            }
            people = [active[k] for k in referrals if k in active and k != study["host"]]
            result.append(
                dict(
                    name=name,
                    code=code,
                    joined=len(people),
                    matched=sum(matches(p, study["target"]) for p in people),
                    completed=sum(
                        j.get("source") == code and j["state"] in {"paid", "returned"} for j in rows
                    ),
                )
            )
        return result

    def _members(self):
        return {
            key: json.loads(value)
            for key, value in self.db.execute(
                "SELECT member,profile FROM members WHERE updated>?", (time.time() - VALID_FOR,)
            )
        }

    def _sessions(self):
        rows = [r for r in self.rows() if r.get("panel")]
        for row in rows:
            self.expire(row)
        return rows

    def _available(self, study, rows):
        excluded = {study["host"]}
        partners = self.partner_map() if study.get("partners") else None
        if not study.get("directory"):
            excluded.update(m for (m,) in self.db.execute("SELECT member FROM enrollment"))
        excluded.update(
            j["reviewer"] for j in rows if j["phase"] not in DONE or j["family"] == study["family"]
        )
        return sum(
            k not in excluded
            and (partners is None or k in partners)
            and matches(p, study["target"])
            and (not study.get("automatic") or not study.get("paid") or p.get("fiber", False))
            for k, p in self._members().items()
        )

    def reach(self, owner, member, data):
        with self.lock:
            target = criteria(data.get("target"))
            family = ""
            prior = data.get("prior", "")
            check(isinstance(prior, str), "Check the previous test.")
            if prior:
                family = self.owned(owner, prior).get("family", prior)
            count = self._available(
                dict(
                    host=member,
                    target=target,
                    family=family,
                    automatic=True,
                    partners=data.get("partners", False),
                    directory=self.directory_enabled
                    and not (data.get("partners") and data.get("paid")),
                    paid=data.get("paid", False),
                ),
                self._sessions(),
            )
            return {"available": count}

    def _offered(self, member, profile, rows, guest):
        excluded = {j["family"] for j in rows if j["reviewer"] == member}
        busy = any(j["phase"] not in DONE | {"invited"} for j in self.rows())
        for owner, info in self.db.execute("SELECT owner,info FROM studies ORDER BY rowid DESC"):
            s = json.loads(info)
            if (
                s.get("automatic")
                or not s.get("target")
                or s["closed"]
                or s["host"] == member
                or s["family"] in excluded
            ):
                continue
            if not matches(profile, s["target"]):
                continue
            if s["paid"] and (
                guest or busy or not self.node.connected or self.node.capacity < SHANNONS
            ):
                continue
            used = sum(
                j["study"] == s["id"]
                and (j["phase"] not in DONE or j["state"] in {"paid", "returned"})
                for j in rows
            )
            if used < s["goal"]:
                yield self.derive("offer", member + s["id"]).hex(), owner, s

    def panel(self, member, action, body, guest=False, community=False):
        with self.lock:
            sessions = self._sessions()
            mine = [j for j in sessions if j["reviewer"] == member]
            active = next((j for j in mine if j["phase"] not in DONE), None)
            if community:
                check(
                    self.directory_enabled and not guest, "This participant service is closed.", 403
                )
            if action in {"leave", "save"}:
                check(not active, "Finish or decline your current test first.", 409)
                with self.db:
                    if action == "leave":
                        self.db.execute("DELETE FROM origins WHERE member=?", (member,))
                        self.db.execute("DELETE FROM enrollment WHERE member=?", (member,))
                        self.db.execute("DELETE FROM members WHERE member=?", (member,))
                        self.db.execute("DELETE FROM referrals WHERE member=?", (member,))
                        self.db.execute("DELETE FROM availability WHERE member=?", (member,))
                        self.db.execute(
                            "UPDATE deliveries SET state='left' WHERE member=? AND state='pending'",
                            (member,),
                        )
                        self.wakeup.set()
                        return {"profile": None}
                    body = body.copy()
                    source = body.pop("source", "")
                    if "publisher" in body:
                        check(not guest and not source, "Use a partner placement to join.")
                        self.attribute(
                            member, body.pop("publisher"), body.pop("partnerConsent", False)
                        )
                    if community:
                        check(
                            not source and body.pop("consent", None) is True,
                            "Confirm eligibility and consent to participate.",
                        )
                        enrollment(self.db, member, body.pop("via", "direct"))
                    fiber = body.pop("fiber", False)
                    check(
                        type(fiber) is bool and not (guest and fiber),
                        "This connection only supports unpaid tests.",
                    )
                    if (
                        source
                        and not self.db.execute(
                            "SELECT 1 FROM members WHERE member=?", (member,)
                        ).fetchone()
                    ):
                        check(
                            isinstance(source, str)
                            and self.db.execute(
                                "SELECT 1 FROM sources WHERE code=?", (source,)
                            ).fetchone(),
                            "This group link has expired. Open a fresh panel link.",
                            409,
                        )
                        self.db.execute("INSERT INTO referrals VALUES(?,?)", (member, source))
                    profile = criteria(body, True)
                    profile["fiber"] = fiber
                    self.db.execute(
                        "INSERT OR REPLACE INTO members VALUES(?,?,?)",
                        (member, json.dumps(profile), time.time()),
                    )
            row = self.db.execute(
                "SELECT profile,updated FROM members WHERE member=?", (member,)
            ).fetchone()
            if not row:
                check(action == "read", "Join the panel first.", 403)
                return {"profile": None}
            profile = json.loads(row[0])
            expired = row[1] + VALID_FOR <= time.time()
            with self.db:
                self.db.execute(
                    "INSERT OR REPLACE INTO availability VALUES(?,?,?)",
                    (member, time.time(), int(guest)),
                )
            self.dispatch()
            offers = [] if expired or active else [*self.inbox(member, guest, community)]
            if not community and not expired and not active:
                offers.extend(self._offered(member, profile, sessions, guest))
            if action in {"claim", "skip", "opened"}:
                chosen = next(
                    ((owner, s) for key, owner, s in offers if key == body.get("key")), None
                )
                check(chosen, "This place is unavailable. Check your current tests.", 409)
                owner, s = chosen
                if action == "claim":
                    job = self._reserve(owner, s, False, member, body.get("invoice"))
                    if s.get("automatic"):
                        self.mark(member, body["key"], "claimed")
                    return {"invite": self.invitation(job)}
                check(s.get("automatic"), "Choose a campaign invitation.")
                self.mark(member, body["key"], action)
                if action == "opened":
                    return {"ok": True}
                return self.panel(member, "read", {}, guest, community)
            check(action in {"read", "save"}, "Unknown panel action.", 404)
            return dict(
                profile=profile,
                expired=expired,
                reserved={"invite": self.invitation(active), "expiresAt": iso(active["deadline"])}
                if active
                else None,
                offers=[
                    dict(
                        key=key,
                        paid=s["paid"],
                        automatic=True,
                        until=s["until"],
                        personal=s["paid"],
                        **({"partner": True} if s.get("partners") else {}),
                    )
                    if s.get("automatic")
                    else dict(key=key, paid=s["paid"])
                    for key, owner, s in offers
                ],
                history=[
                    dict(
                        date=iso(j["created"]),
                        paid=j["state"] == "paid",
                        personal=bool(j.get("personal")),
                        split=bool(j.get("parts")),
                    )
                    for j in mine
                    if j["state"] in {"paid", "returned"}
                ],
            )
