"""AdGlance studies and single-use participant sessions. Settlement uses the original local Fiber service."""

import base64
import json
import secrets
import time
from jobs import Jobs, check, digest, iso, line, DONE, SHANNONS

ACTIONS = (
    "Shop now",
    "Book now",
    "Sign up",
    "Learn more",
    "Get in touch",
    "Download",
    "Visit a store",
    "Other / not sure",
)
FINISHED = {"returned", "paid"}
PUBLIC = (
    "id",
    "state",
    "stage",
    "paymentHash",
    "error",
    "invoiceStatus",
    "payerStatus",
    "fee",
    "editorBefore",
    "editorAfter",
    "reviewerBefore",
    "reviewerAfter",
)

from panel import Panel, criteria, audience
from rewards import Rewards
from partners import Partners


class Studies(Partners, Panel, Rewards, Jobs):
    def __init__(self, root, node):
        super().__init__(root, node)
        self.init_panel()
        self.init_partners()
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS studies(id TEXT PRIMARY KEY,owner TEXT NOT NULL,info TEXT NOT NULL,image BLOB NOT NULL)"
        )

    def owned(self, owner, ident):
        row = self.db.execute(
            "SELECT info FROM studies WHERE id=? AND owner=?", (ident, owner)
        ).fetchone()
        check(row, "This test isn’t available in this browser.", 404)
        return json.loads(row[0])

    def photo(self, owner, ident):
        with self.lock:
            self.owned(owner, ident)
            return self.db.execute("SELECT image FROM studies WHERE id=?", (ident,)).fetchone()[0]

    def new(self, owner, data, member=None):
        target = None
        data = data.copy()
        automatic = data.pop("automatic", False)
        partners = data.pop("partners", False)
        check(
            type(partners) is bool and (not partners or automatic),
            "Use automatic matching for partner campaigns.",
        )
        check(
            type(automatic) is bool and (not automatic or "target" in data),
            "Choose campaign filters.",
        )
        if "target" in data:
            check(member, "Open the panel in your browser first.", 403)
            data = data.copy()
            target = criteria(data.pop("target"))
            data["audience"] = audience(target)
        check(
            set(data) == {"title", "audience", "offer", "goal", "action", "paid", "image", "prior"},
            "Complete the test brief.",
        )
        check(type(data["goal"]) is int and 1 <= data["goal"] <= 100, "Choose 1 to 100 responses.")
        check(
            type(data["paid"]) is bool and data["action"] in ACTIONS[:-1],
            "Choose an intended next step.",
        )
        if partners and data["paid"]:
            check(
                self.partner_lab and data["goal"] <= 3,
                "Choose 1–3 distinct participant receivers on this private lab.",
                409,
            )
        check(
            automatic or not data["paid"] or self.node.connected,
            "Start the dedicated Fiber devnet first.",
            409,
        )
        check(
            isinstance(data["image"], str) and isinstance(data["prior"], str),
            "Check your image and revision.",
        )
        photo = base64.b64decode(data["image"], validate=True)
        check(
            len(photo) <= 3_500_000
            and photo.startswith(b"\xff\xd8\xff")
            and photo.endswith(b"\xff\xd9"),
            "Choose a JPG, PNG or WebP image.",
        )
        clean = {
            k: line(data[k], limit)
            for k, limit in (("title", 80), ("audience", 100), ("offer", 240))
        }
        clean.update({k: data[k] for k in ("action", "paid", "goal", "prior")})
        clean.update(id=secrets.token_hex(16), createdAt=iso(time.time()), closed=False)
        with self.lock, self.db:
            prior = self.owned(owner, clean["prior"]) if clean["prior"] else None
            if target:
                clean.update(
                    target=target,
                    host=member,
                    family=prior.get("family", prior["id"]) if prior else clean["id"],
                )
                if automatic:
                    clean["automatic"] = True
                    if partners:
                        clean["partners"] = True
                    if self.directory_enabled and not (partners and data["paid"]):
                        clean["directory"] = True
            self.db.execute(
                "INSERT INTO studies VALUES (?,?,?,?)",
                (clean["id"], owner, json.dumps(clean), photo),
            )
        if automatic:
            self.wakeup.set()
            self.dispatch()
        return {"id": clean["id"]}

    def view(self, job, editor=True):
        obj = {k: job.get(k) for k in (PUBLIC if editor else ("state", "stage"))}
        obj.update(network="local" if job["unpaid"] else "devnet", expiresAt=iso(job["deadline"]))
        if job.get("personal"):
            obj["personal"] = True
            obj["retry"] = job["phase"] == "replace"
            obj.pop("paymentHash", None)
        if job.get("parts"):
            obj["split"] = True
            obj["participantPaid"] = job["parts"][0]["phase"] == "paid"
            if editor:
                obj["shares"] = [self.public_share(p) for p in job["parts"]]
        if editor:
            obj.update(station=job.get("station", False))
            obj.update(
                createdAt=iso(job["created"]),
                amount=0 if job["unpaid"] else SHANNONS,
                claimed=bool(job.get("reviewer")),
            )
            if job.get("parts"):
                obj["amount"] = job["parts"][0]["amount"]
            if job["state"] in FINISHED:
                obj.update(
                    recall=job["original"],
                    action=job["action"],
                    confusion=job["confusion"],
                    grade=job.get("grade"),
                )
            if not obj["claimed"] and (
                job["state"] == "held" or (job["unpaid"] and job["state"] == "invited")
            ):
                obj["invite"] = self.invitation(job)
        elif (
            job.get("station")
            and job["unpaid"]
            and job["state"] == "returned"
            and not job.get("continued")
        ):
            owner = self.db.execute("SELECT editor FROM jobs WHERE id=?", (job["id"],)).fetchone()[
                0
            ]
            s = self.owned(owner, job["study"])
            count = sum(
                r["study"] == job["study"] and r["state"] in FINISHED for r in self.rows(owner)
            )
            obj["nextAllowed"] = not s["closed"] and count < s["goal"]
        return obj

    def mine(self, owner):
        with self.lock:
            all_jobs = self.rows(owner)
            studies = []
            for (row,) in self.db.execute(
                "SELECT info FROM studies WHERE owner=? ORDER BY rowid DESC", (owner,)
            ):
                s = json.loads(row)
                s["count"] = sum(j["study"] == s["id"] and j["state"] in FINISHED for j in all_jobs)
                s.pop("host", None)
                studies.append(s)
            return {"studies": studies}

    def study(self, owner, ident, action=None, body=None):
        with self.lock:
            s = self.owned(owner, ident)
            rows = [j for j in self.rows(owner) if j["study"] == ident]
            for j in rows:
                self.expire(j)
            if not action:
                if s.get("target"):
                    s["available"] = self._available(s, self._sessions())
                    s["active"] = sum(j["phase"] not in DONE for j in rows)
                    if s.get("automatic"):
                        s["delivery"] = self.dispatch()[ident]
                    else:
                        s["sources"] = self.sources(s, rows)
                    del s["host"]
                return {**s, "jobs": [self.view(j) for j in reversed(rows)]}
            if action == "source":
                check(not s.get("automatic"), "Automatic campaigns use member inboxes.", 409)
                check(
                    sum(j["state"] in FINISHED for j in rows) < s["goal"],
                    "This test is finished.",
                    409,
                )
                return self.source(s, body)
            if action in ("grade", "cancel"):
                job = next((j for j in rows if j["id"] == body.get("job")), None)
                check(job, "Unknown response.", 404)
                if action == "grade":
                    check(
                        job["state"] in FINISHED
                        and body.get("grade") in ("clear", "partial", "missed"),
                        "Check this response and score.",
                    )
                    job["grade"] = body["grade"]
                    self.write(job)
                else:
                    check(job["state"] not in DONE, "The invitation is closed.", 409)
                    self.decline(job)
                    self.wakeup.set()
                return {"ok": True}
            check(
                not any(j["state"] not in DONE for j in rows),
                "Finish the current invitation first.",
                409,
            )
            if action == "close":
                s["closed"] = True
                with self.db:
                    self.db.execute("UPDATE studies SET info=? WHERE id=?", (json.dumps(s), ident))
                return {"ok": True}
            if action == "delete":
                check(not s["paid"], "Paid records must remain available.", 409)
                with self.db:
                    self.db.executemany(
                        "DELETE FROM jobs WHERE id=? AND editor=?", [(j["id"], owner) for j in rows]
                    )
                    self.db.execute(
                        "DELETE FROM referrals WHERE code IN (SELECT code FROM sources WHERE study=?)",
                        (ident,),
                    )
                    self.db.execute("DELETE FROM sources WHERE study=?", (ident,))
                    self.db.execute("DELETE FROM deliveries WHERE study=?", (ident,))
                    self.db.execute("DELETE FROM studies WHERE id=? AND owner=?", (ident, owner))
                return {"ok": True}
            check(action == "seat", "Unexpected action.", 404)
            check("target" not in s, "Only matched participants may claim a place.", 409)
            station = body.get("station", False)
            check(
                type(station) is bool and not (station and s["paid"]),
                "Stations are for unpaid tests.",
            )
            check(
                not s["closed"] and sum(j["state"] in FINISHED for j in rows) < s["goal"],
                "This test is finished.",
                409,
            )
            return self.view(self._reserve(owner, s, station))

    def _reserve(self, owner, s, station, member=None, invoice=None):
        check(
            not s["paid"] or not getattr(self, "lab_busy", False),
            "The local receiver check is in progress.",
            409,
        )
        ident = s["id"]
        now = time.time()
        job = dict(
            id=secrets.token_hex(16),
            study=ident,
            stage="ready",
            created=now,
            deadline=now + 3600,
            state="invited",
            phase="invited",
            fee=0,
            error="",
            unpaid=not s["paid"],
            station=station,
        )
        if member:
            job.update(panel=True, reviewer=member, family=s["family"], deadline=now + 600)
            if s.get("directory"):
                job["directory"] = True
            ref = self.db.execute(
                "SELECT r.code FROM referrals r JOIN sources s ON s.code=r.code WHERE r.member=? AND s.study=?",
                (member, ident),
            ).fetchone()
            if ref:
                job["source"] = ref[0]
        if s.get("partners"):
            code = self.partner_map().get(member)
            check(
                code and s.get("automatic") and member != s["host"],
                "An active partner referral is required.",
                409,
            )
            job["publisher"] = code
        if s["paid"] and s.get("partners"):
            check(invoice is None, "Only the assigned local demo receivers can be used.")
            self.reserve_split(job)
        elif s["paid"] and s.get("automatic"):
            self.reserve_personal(job, invoice)
        elif s["paid"]:
            check(
                self.node.connected and self.node.capacity >= SHANNONS,
                "Check the dedicated channel and test capacity.",
                409,
            )
            check(
                not any(
                    not x.get("personal") and x["phase"] not in DONE | {"invited"}
                    for x in self.rows()
                ),
                "Wait for the operator channel to settle.",
                409,
            )
            job.update(
                nonce=secrets.token_hex(32),
                channel=self.node.identity,
                deadline=now + 600,
                phase="prepare",
                state="funding",
            )
            job["paymentHash"] = "0x" + digest(self.preimage(job))
        with self.db:
            self.db.execute(
                "INSERT INTO jobs(id,editor,invite,info) VALUES(?,?,?,?)",
                (job["id"], owner, digest(self.invitation(job)), json.dumps(job)),
            )
        self.wakeup.set()
        return job

    def play(self, token, session, action, body, member=None, guest=False, community=False):
        with self.lock:
            row = self.db.execute(
                "SELECT info FROM jobs WHERE invite=?", (digest(token),)
            ).fetchone()
            check(row, "Invalid invitation.", 404)
            j = json.loads(row[0])
            check(
                not community or (j.get("directory") and j.get("panel")),
                "This test is private.",
                403,
            )
            check(
                not guest or (j.get("panel") and j["unpaid"]),
                "Only local panel tests are available.",
                403,
            )
            if j.get("panel"):
                check(member, "This test belongs to a panel member.", 403)
                session = member
            self.expire(j)
            if not j.get("reviewer"):
                check(
                    action == "read" and j["state"] in {"held", "invited"},
                    "This invitation has closed.",
                    409,
                )
                j["reviewer"] = session
                self.write(j)
            check(
                secrets.compare_digest(j["reviewer"], session),
                "This invitation was opened in another browser.",
                403,
            )
            if action == "read":
                return self.view(j, False)
            if action == "replace":
                check(
                    j.get("personal") and j["phase"] == "replace" and j.get("original"),
                    "This payment is not eligible for replacement.",
                    409,
                )
                self.reserve_personal(j, body.get("invoice"), True)
                self.write(j)
                self.wakeup.set()
                return self.view(j, False)
            if action == "next":
                check(self.view(j, False).get("nextAllowed"), "This station has finished.", 409)
                owner = self.db.execute(
                    "SELECT editor FROM jobs WHERE id=?", (j["id"],)
                ).fetchone()[0]
                latest = next(r for r in self.rows(owner) if r["study"] == j["study"])
                check(latest["id"] == j["id"], "The owner started another session.", 409)
                nxt = self.study(owner, j["study"], "seat", {"station": True})
                j["continued"] = True
                self.write(j)
                return {"invite": nxt["invite"]}
            if action == "decline":
                self.decline(j)
                self.wakeup.set()
                return self.view(j, False)
            if action == "submit":
                check(
                    set(body) == {"recall", "action", "confusion"} and body["action"] in ACTIONS,
                    "Complete both questions.",
                )
                recall = line(body["recall"], 450)
                check(len(recall) >= 3, "Describe the offer or choose I don’t remember.")
                confusion = "" if body["confusion"] == "" else line(body["confusion"], 240)
                if j.get("original"):
                    check(
                        (j["original"], j["action"], j["confusion"])
                        == (recall, body["action"], confusion),
                        "A different answer was already sent.",
                        409,
                    )
                    return self.view(j, False)
            check(
                j["state"] == ("invited" if j["unpaid"] else "held") and not j.get("cancel"),
                "This invitation isn’t active.",
                409,
            )
            if action == "start":
                check(j["stage"] == "ready", "You can only see the ad once.", 409)
                image = self.db.execute(
                    "SELECT image FROM studies WHERE id=?", (j["study"],)
                ).fetchone()
                check(image, "This test has closed.", 409)
                j.update(stage="viewing", started=time.time())
                self.write(j)
                return {"image": base64.b64encode(image[0]).decode()}
            if action == "finish":
                check(
                    j["stage"] == "viewing" and time.time() - j["started"] >= 5,
                    "Complete the full five seconds.",
                    409,
                )
                j.update(stage="answer")
            else:
                check(
                    action == "submit" and j["stage"] == "answer",
                    "Finish viewing the ad first.",
                    409,
                )
                j.update(
                    stage="complete",
                    original=recall,
                    action=body["action"],
                    confusion=confusion,
                    purge=True,
                )
                if j["unpaid"]:
                    j.update(phase="returned", state="returned")
                elif j.get("personal"):
                    j.update(phase="reward", state="settling")
                else:
                    j.update(phase="release", state="settling")
            self.write(j)
            self.wakeup.set()
            return self.view(j, False)

    def tick(self):
        with self.lock:
            urgent = super().tick()
            self.dispatch()
            return urgent
