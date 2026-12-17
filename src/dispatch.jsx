import { useEffect, useRef, useState } from "react";
import {
  Bell,
  BellRing,
  Check,
  CircleCheck,
  Clock,
  Radio,
  ArrowRight,
  ShieldCheck,
  Users,
  Zap,
  Wallet,
  Inbox,
  Activity,
} from "lucide-react";
import { api, stamp, settled, units } from "./core";

export function LiveCampaign({ study: s }) {
  const d = s.delivery;
  const [headline, copy] = {
    waiting: [
      "Waiting for matches",
      "AdGlance keeps checking for new eligible members. Your filters stay unchanged.",
    ],
    offline: [
      "Waiting for Fiber",
      "No one will be asked to work until a devnet payment route is ready.",
    ],
    busy: [
      "Waiting for a channel",
      "All ready receiver channels are reserved. Available places reopen as rewards settle.",
    ],
    collecting: [
      "Collecting responses",
      "Members have reserved places. A decline or timeout reopens a place automatically.",
    ],
    inviting: [
      "Invitations sent",
      "AdGlance delivered private invitations to matching inboxes. Unanswered invitations rotate after 15 minutes.",
    ],
    full: ["Goal reached", "All requested responses are in. You can score the answers below."],
    closed: ["Campaign closed", "No further invitations will be sent."],
    exception: [
      "Reward needs attention",
      "A payment has not settled. The answer stays private while payment is unresolved. Check the receipt below.",
    ],
  }[d.status] || ["Checking matches", "Checking the participant network…"];
  return (
    <div className="box invite autopilot">
      <div className="between">
        <span className="label">Automatic delivery</span>
        <Radio />
      </div>
      <h3>{headline}</h3>
      <p>{copy}</p>
      {s.paid && (
        <small>
          1 test CKB per response · {d.paid} of {s.goal} settled
        </small>
      )}
      <a href="#operations" className="link">
        View operations <ArrowRight />
      </a>
    </div>
  );
}
export function Delivery({ study: s }) {
  const d = s.delivery;
  const metrics = [
    ["Eligible now", d.matches],
    ["Invited", d.sent],
    ["Opened", d.opened],
    ["In progress", s.active],
    ["Completed", d.done],
  ];
  return (
    <section className="dispatch">
      <div className="between">
        <h3>{s.partners ? "Partner delivery" : "Campaign delivery"}</h3>
        <span className="tag">
          {d.done} / {s.goal} responses
        </span>
      </div>
      <div className="pipeline">
        {metrics.map(([label, n]) => (
          <div key={label}>
            <b>{n}</b>
            <small>{label}</small>
          </div>
        ))}
      </div>
      <div className="progress-track">
        <i style={{ width: (100 * d.done) / s.goal + "%" }} />
      </div>
      <p>
        {d.pending} open invitations · {d.skipped} passed · {d.expired} timed out · {d.remaining}{" "}
        places still needed
      </p>
      <small>
        Eligible now counts uninvited profiles that match your filters. Opened counts invitations
        displayed in a participant’s inbox. Invitations go to matching inboxes in this panel.
      </small>
      {s.paid && (
        <div className="note">
          <strong>Nervos Fiber · {units(settled(s.jobs).total)} test CKB confirmed</strong>
          <p>
            Maximum {s.goal} test CKB. {d.owed} submitted rewards awaiting confirmation. Each
            response counts once all its payments are verified.
          </p>
        </div>
      )}
    </section>
  );
}
export function Operations() {
  const [data, set] = useState(),
    [error, fail] = useState("");
  useEffect(() => {
    let running = true,
      timer;
    async function read() {
      try {
        const r = await api("studies/operations");
        if (running) {
          set(r);
          fail("");
        }
      } catch (e) {
        if (running) fail(e.message);
      }
      if (running) timer = setTimeout(read, 3000);
    }
    read();
    return () => {
      running = false;
      clearTimeout(timer);
    };
  }, []);
  return (
    <article className="wrap narrow inner">
      <span className="label">AdGlance · Local pilot</span>
      <h1>
        Campaign <em>operations</em>
      </h1>
      <p className="sub">
        Monitor automatic invitations, audience gaps and reward confirmations for your campaigns.
        Counts update as members join and respond.
      </p>
      {error && <div role="alert">{error}</div>}
      {data && (
        <>
          <div className="ops-summary">
            {[
              [Users, "Active profiles", data.members],
              [Inbox, "Inbox invitations", data.sent],
              [CircleCheck, "Completed", data.done],
              [Zap, "Test CKB settled", data.paid],
            ].map(([Icon, name, n]) => (
              <div key={name}>
                <Icon />
                <strong>{n}</strong>
                <small>{name}</small>
              </div>
            ))}
          </div>
          <div className="note">
            <b>
              {data.routed ? "Fiber recipient channels connected" : "Participant payments offline"}
            </b>
            <p>
              {data.routed
                ? data.freeRoutes +
                  " of " +
                  data.routes +
                  " channels free. A separate invoice and channel allow each participant to be paid in parallel."
                : "Paid campaigns wait for a dedicated Fiber devnet with participant channels. Unpaid pilots can run now."}{" "}
              Profiles are self-reported and expire after 30 days.{" "}
              {data.directory
                ? "The volunteer intake is configured. Partner distribution is independent of campaign launch."
                : "Public recruitment is off. Campaigns can only invite existing local members."}
            </p>
          </div>
          {data.directory && (
            <section className="box">
              <h3>Volunteer intake</h3>
              <p>
                Counts reflect enrolled browser profiles. A referral channel doesn’t verify a
                person’s identity or membership.
              </p>
              {data.channels.length === 0 ? (
                <p>
                  No sign-ups yet. A partner needs to list the panel before their members can
                  discover it.
                </p>
              ) : (
                data.channels.map((c) => (
                  <div key={c.source} className="item">
                    <span>
                      <b>{c.source}</b>
                      <small>
                        {c.enrolled} joined · {c.completed} submitted · {c.fiberOptIn} opted into
                        Fiber · {c.settled} received a test reward
                      </small>
                    </span>
                  </div>
                ))
              )}
            </section>
          )}
          <div className="between">
            <h3>Campaigns</h3>
            <div className="row">
              <a className="link" href="#rewards">
                Fiber payments
              </a>
              <a className="link" href="#demo">
                Try the scale demo
              </a>
              <a className="btn small" href="#new">
                New campaign <ArrowRight />
              </a>
            </div>
          </div>
          {!data.campaigns.length && (
            <div className="blank">
              <Activity />
              <h3>No automatic campaigns yet</h3>
              <p>
                Choose your audience and launch a campaign. AdGlance will check for matches in the
                background.
              </p>
            </div>
          )}
          {data.campaigns.map((s) => (
            <a className="item" key={s.id} href={"#test/" + s.id}>
              <span>
                <strong>{s.title}</strong>
                <small>
                  {s.audience} · {s.delivery.sent} invited · {s.delivery.done}/{s.goal} finished
                </small>
              </span>
              <b>
                {
                  {
                    waiting: "Needs matches",
                    offline: "Waiting for Fiber",
                    busy: "Channel busy",
                    collecting: "Collecting",
                    inviting: "Inviting",
                    full: "Complete",
                    closed: "Closed",
                    exception: "Check reward",
                  }[s.delivery.status]
                }
              </b>
              <ArrowRight />
            </a>
          ))}
        </>
      )}
    </article>
  );
}

export function Alerts({ offers, member }) {
  const supported = typeof Notification !== "undefined" && isSecureContext;
  const [opt, setOpt] = useState(
    () =>
      supported &&
      Notification.permission === "granted" &&
      localStorage.getItem("ag_notify") === "yes",
  );
  const [note, say] = useState("");
  const opened = useRef(new Set());
  async function toggle() {
    if (opt) {
      setOpt(false);
      localStorage.removeItem("ag_notify");
      say("Inbox only.");
      return;
    }
    try {
      if ((await Notification.requestPermission()) !== "granted") throw Error();
      localStorage.setItem("ag_notify", "yes");
      setOpt(true);
      say("Alerts are on while your panel is open.");
    } catch {
      say("Browser alerts are unavailable. Your inbox still works.");
    }
  }
  const inbox = offers.filter((o) => o.automatic);
  useEffect(() => {
    if (!member || document.hidden) return;
    for (const o of inbox) {
      if (!opened.current.has(o.key)) {
        opened.current.add(o.key);
        api("panel/opened", { key: o.key }).catch(() => opened.current.delete(o.key));
      }
    }
  }, [offers, member]);
  useEffect(() => {
    if (!opt || !member) return;
    for (const o of inbox) {
      const id = "ag_notice_" + o.key;
      if (localStorage.getItem(id) || Date.parse(o.until) <= Date.now()) continue;
      try {
        const alert = new Notification("New AdGlance invitation", {
          body: o.personal
            ? "A paid devnet study matches your profile."
            : "A five-second test matches your profile.",
          icon: "./mark.svg",
          tag: id,
        });
        alert.onclick = () => {
          window.focus();
          alert.close();
        };
        localStorage.setItem(id, o.until);
      } catch {
        say("Browser alerts are unavailable. Check this inbox.");
      }
    }
  }, [offers, opt, member]);
  return (
    <div className="inbox-notice">
      <div className="between">
        <b>
          <BellRing />
          Your inbox
        </b>
        {supported && (
          <button className="link" onClick={toggle}>
            {opt ? "Turn off alerts" : "Enable alerts"}
          </button>
        )}
      </div>
      <small aria-live="polite">
        {inbox.length
          ? inbox.length + " invitation" + (inbox.length === 1 ? "" : "s") + " waiting. "
          : ""}
        {note ||
          (opt
            ? "Browser alerts are on while this panel is open."
            : "New invitations appear here automatically. Browser alerts need an open panel and permission.")}
      </small>
    </div>
  );
}
export function Offer({ o, index, busy, send }) {
  const [invoice, set] = useState("");
  return (
    <div className="offer">
      <div className="between">
        <span className="number">
          <Inbox />
          INVITE {String(index + 1).padStart(2, "0")}
        </span>
        <span className="tag">
          {o.partner && o.paid
            ? "0.70 test CKB · demo"
            : o.personal
              ? "1 test CKB"
              : o.paid
                ? "Local node demo"
                : "Unpaid"}
        </span>
      </div>
      <h3>Five-second ad test</h3>
      <p>One image · Two questions · About a minute</p>
      {o.automatic && (
        <small>Accept by {stamp(o.until)}. Your place lasts ten minutes once reserved.</small>
      )}
      {o.partner && o.paid ? (
        <small>
          Partner test · On completion, 0.70 test CKB goes to the participant node, 0.20 to the
          partner node and 0.10 to AdGlance. All nodes are operated locally. No personal payout or
          cash value.
        </small>
      ) : o.personal ? (
        <>
          <label>
            One-use Fiber devnet invoice
            <input
              autoComplete="off"
              maxLength={4096}
              value={invoice}
              onChange={(e) => set(e.target.value.trim())}
              placeholder="fibd…"
            />
          </label>
          <small>
            Use a fresh, signed 1 test CKB invoice from your connected receiver with at least 15
            minutes left. Never paste keys. Your complete answer triggers payment even if you forget
            the ad.
          </small>
        </>
      ) : (
        <small>
          {o.paid
            ? "Test CKB moves between the host’s nodes. You receive no personal payment."
            : "Your answers go to the business. Leave out personal information."}
        </small>
      )}
      <div className="row">
        <button
          className="btn small"
          disabled={busy || (o.personal && !o.partner && !invoice)}
          onClick={() =>
            send("claim", { key: o.key, ...(o.personal && !o.partner ? { invoice } : {}) })
          }
        >
          Reserve my place <ArrowRight />
        </button>
        {o.automatic && (
          <button className="link" disabled={busy} onClick={() => send("skip", { key: o.key })}>
            Pass
          </button>
        )}
      </div>
    </div>
  );
}
