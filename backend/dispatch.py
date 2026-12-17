"""Durable targeted inbox delivery for local AdGlance campaigns."""

import json
import secrets
import time
from jobs import DONE, iso

WINDOW = 15 * 60


class Dispatch:
    def init_dispatch(self):
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS deliveries(
          study TEXT NOT NULL, member TEXT NOT NULL, ticket TEXT UNIQUE NOT NULL,
          state TEXT NOT NULL, posted REAL NOT NULL, until REAL NOT NULL, opened REAL,
          PRIMARY KEY(study, member));
        CREATE INDEX IF NOT EXISTS inbox_member ON deliveries(member,state);
        CREATE TABLE IF NOT EXISTS availability(
          member TEXT PRIMARY KEY, active REAL NOT NULL, guest INTEGER NOT NULL);
        """)

    def routed(self):
        return bool(self.node.connected and getattr(self.node, "receivers", {}))

    def free_routes(self, rows, split_study=None):
        if not self.routed() or getattr(self, "lab_busy", False):
            return 0
        from shares import locked_channels

        reserved = locked_channels(rows)
        if split_study:
            if not self.split_ready():
                return 0
            reserved.update(
                j["parts"][0]["channel"]
                for j in rows
                if j.get("parts") and j["study"] == split_study and j["state"] == "paid"
            )
        return len(set(self.node.receivers.values()) - reserved)

    def dispatch(self):
        """Fill only vacant places, including after restarts, passes and timeouts."""
        from panel import matches

        with self.lock:
            now = time.time()
            records = [
                (owner, s)
                for owner, raw in self.db.execute("SELECT owner,info FROM studies ORDER BY rowid")
                if (s := json.loads(raw)).get("automatic")
            ]
            if not records:
                return {}
            members = self._members()
            partners = self.partner_map()
            community = {m for (m,) in self.db.execute("SELECT member FROM enrollment")}
            presence = {
                m: (t, guest)
                for m, t, guest in self.db.execute("SELECT member,active,guest FROM availability")
            }
            sessions = self._sessions()
            working = {j["reviewer"] for j in sessions if j["phase"] not in DONE}
            free = self.free_routes(sessions)
            counts = dict(self.db.execute("SELECT member,count(*) FROM deliveries GROUP BY member"))
            result = {}
            with self.db:
                for owner, s in records:
                    ident = s["id"]
                    jobs = [j for j in sessions if j["study"] == ident]
                    done = sum(j["state"] in {"paid", "returned"} for j in jobs)
                    paid = sum(j["state"] == "paid" for j in jobs)
                    active = sum(j["phase"] not in DONE for j in jobs)
                    owed = sum(
                        bool(j.get("personal") and j.get("original") and j["state"] != "paid")
                        for j in jobs
                    )
                    seen = {j["reviewer"] for j in sessions if j["family"] == s["family"]}
                    eligible = {
                        m
                        for m, p in members.items()
                        if m != s["host"]
                        and m not in seen
                        and (not s.get("partners") or m in partners)
                        and (m not in community or (self.directory_enabled and s.get("directory")))
                        and matches(p, s["target"])
                        and (not s["paid"] or (p.get("fiber") and not presence.get(m, (0, 1))[1]))
                    }
                    prior = {
                        m: (state, t)
                        for m, state, t in self.db.execute(
                            "SELECT member,state,until FROM deliveries WHERE study=?", (ident,)
                        )
                    }
                    room = max(0, s["goal"] - done - active)
                    slots = (
                        self.free_routes(sessions, ident)
                        if s.get("partners") and s["paid"]
                        else free
                    )
                    blocked = s["paid"] and not slots
                    cap = 0 if blocked or s["closed"] else min(room, slots if s["paid"] else room)
                    outstanding = 0
                    for m, (state, until) in prior.items():
                        if state != "pending":
                            continue
                        if s["closed"] or not room:
                            state = "closed"
                        elif until <= now:
                            state = "expired"
                        elif m not in eligible:
                            state = "changed"
                        elif not blocked:
                            outstanding += 1
                            continue
                        else:
                            # Route outages must not silently turn a paid campaign into a free one.
                            continue
                        self.db.execute(
                            "UPDATE deliveries SET state=? WHERE study=? AND member=?",
                            (state, ident, m),
                        )
                    available = eligible - working - prior.keys()
                    candidates = sorted(
                        available,
                        key=lambda m: (
                            presence.get(m, (0, 0))[0] < now - 90,
                            counts.get(m, 0),
                            -presence.get(m, (0, 0))[0],
                            m,
                        ),
                    )
                    uncovered = max(0, room - outstanding - len(candidates))
                    for m in candidates[: max(0, cap - outstanding)]:
                        self.db.execute(
                            "INSERT INTO deliveries VALUES(?,?,?,'pending',?,?,NULL)",
                            (ident, m, secrets.token_urlsafe(24), now, now + WINDOW),
                        )
                        counts[m] = counts.get(m, 0) + 1
                        outstanding += 1
                    sent, opened, skips, expired = self.db.execute(
                        """SELECT count(*),count(opened),count(CASE WHEN state='skip' THEN 1 END),
                          count(CASE WHEN state='expired' THEN 1 END) FROM deliveries WHERE study=?""",
                        (ident,),
                    ).fetchone()
                    skips += sum(j["state"] == "cancelled" for j in jobs)
                    expired += sum(j["state"] == "expired" for j in jobs)
                    status = (
                        "closed"
                        if s["closed"]
                        else "full"
                        if done >= s["goal"]
                        else "exception"
                        if any(
                            j.get("error") and j.get("original") and j["state"] != "paid"
                            for j in jobs
                        )
                        else "collecting"
                        if active
                        else "offline"
                        if s["paid"] and not self.routed()
                        else "busy"
                        if blocked
                        else "inviting"
                        if outstanding
                        else "waiting"
                    )
                    result[ident] = dict(
                        status=status,
                        sent=sent,
                        opened=opened,
                        skipped=skips,
                        expired=expired,
                        pending=outstanding,
                        done=done,
                        paid=paid,
                        owed=owed,
                        remaining=s["goal"] - done,
                        uncovered=uncovered,
                        matches=max(0, len(available) - max(0, sent - len(prior))),
                    )
            return result

    def operations(self, owner):
        from recruitment import counts

        with self.lock:
            current = self.dispatch()
            campaigns = []
            for (raw,) in self.db.execute(
                "SELECT info FROM studies WHERE owner=? ORDER BY rowid DESC", (owner,)
            ):
                s = json.loads(raw)
                if s.get("automatic"):
                    campaigns.append(
                        dict(
                            id=s["id"],
                            title=s["title"],
                            audience=s["audience"],
                            goal=s["goal"],
                            delivery=current[s["id"]],
                        )
                    )
            return dict(
                members=len(self._members()),
                routed=self.routed(),
                campaigns=campaigns,
                routes=len(self.node.receivers) if self.routed() else 0,
                freeRoutes=self.free_routes(self._sessions()),
                directory=self.directory_enabled,
                channels=counts(self) if self.directory_enabled else [],
                **{k: sum(s["delivery"][k] for s in campaigns) for k in ("sent", "done", "paid")},
            )

    def inbox(self, member, guest, community=False):
        free = self.free_routes(self.rows())
        for ticket, until, owner, raw in self.db.execute(
            """SELECT d.ticket,d.until,s.owner,s.info FROM deliveries d
            JOIN studies s ON d.study=s.id WHERE d.member=? AND d.state='pending' AND d.until>? ORDER BY d.posted""",
            (member, time.time()),
        ):
            s = json.loads(raw)
            if community and not s.get("directory"):
                continue
            if s["paid"] and (
                guest
                or not free
                or (s.get("partners") and not self.free_routes(self.rows(), s["id"]))
            ):
                continue
            yield ticket, owner, {**s, "until": iso(until)}

    def mark(self, member, key, action):
        with self.db:
            if action == "opened":
                self.db.execute(
                    "UPDATE deliveries SET opened=COALESCE(opened,?) WHERE member=? AND ticket=? AND state='pending'",
                    (time.time(), member, key),
                )
            else:
                self.db.execute(
                    "UPDATE deliveries SET state=?,opened=COALESCE(opened,?) WHERE member=? AND ticket=? AND state='pending'",
                    (action, time.time(), member, key),
                )
