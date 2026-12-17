import { useEffect, useState } from "react";
import {
  ArrowRight,
  Users,
  MapPin,
  Check,
  Clock,
  ArrowLeft,
  Eye,
  SlidersHorizontal,
  Radio,
  Smartphone,
  ScanEye,
  Settings2,
  CircleCheck,
  Copy,
  ShieldCheck,
  Plus,
  X,
  RefreshCw,
} from "lucide-react";
import { Alerts, Offer } from "./dispatch";
import { api, stamp } from "./core";

const ages = ["18–24", "25–34", "35–44", "45–54", "55+"];
const genders = ["Woman", "Man", "Nonbinary"];
const categories = [
  "Food & drink",
  "Skincare & beauty",
  "Clothing & shoes",
  "Travel & transport",
  "Sports & fitness",
  "Gaming",
  "Developer tools",
  "Crypto wallets",
];
export const blankTarget = { city: "", age: "", gender: "", topic: "" };
const empty = { city: "", age: "", gender: "", topics: [] };
function Select({ label, value, options, placeholder, change, required }) {
  return (
    <label>
      {label}
      <select value={value} required={required} onChange={(e) => change(e.target.value)}>
        <option value="">{placeholder}</option>
        {options.map((x) => (
          <option key={x}>{x}</option>
        ))}
      </select>
    </label>
  );
}
function Filters({ data, set, participant = false }) {
  const change = (k) => (v) => set({ ...data, [k]: v });
  return (
    <div className="criteria">
      {!participant && (
        <Select
          label="Used in the past 30 days"
          placeholder="Any category"
          value={data.topic}
          options={categories}
          change={change("topic")}
        />
      )}
      <label>
        City{participant ? " (optional)" : ""}
        <input
          value={data.city}
          maxLength={50}
          placeholder={participant ? "e.g. Lagos" : "Any city"}
          onChange={(e) => change("city")(e.target.value)}
        />
      </label>
      <Select
        label="Age group"
        required={participant}
        placeholder={participant ? "Choose a range" : "All adults"}
        value={data.age}
        options={ages}
        change={change("age")}
      />
      <Select
        label={participant ? "Gender (optional)" : "Gender"}
        placeholder={participant ? "Prefer not to say" : "Any gender"}
        value={data.gender}
        options={genders}
        change={change("gender")}
      />
    </div>
  );
}
export function Audience({ target, set, prior, goal, paid, partners }) {
  const [count, show] = useState(null),
    [problem, fail] = useState("");
  useEffect(() => {
    if (!target) return;
    let alive = true,
      timer;
    fail("");
    show(null);
    async function load() {
      try {
        const r = await api("studies/reach", { target, paid, partners, prior: prior || "" });
        if (alive) {
          show(r.available);
          fail("");
        }
      } catch (e) {
        if (alive) {
          show(null);
          fail(e.message);
        }
      }
      if (alive) timer = setTimeout(load, 6500);
    }
    timer = setTimeout(load, 250);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [target, prior, paid, partners]);
  return (
    <section className="box recruit">
      <h3>3. Find your audience</h3>
      <div className="options">
        <button
          type="button"
          aria-pressed={!!target}
          onClick={() => {
            if (!target) set(blankTarget);
          }}
        >
          <Users />
          Automatic matching
        </button>
        <button type="button" aria-pressed={!target} onClick={() => set(null)}>
          <ArrowRight />
          Direct invitations
        </button>
      </div>
      {target ? (
        <>
          <Filters data={target} set={set} />
          <div className="reach" aria-live="polite">
            <strong>{count ?? "–"}</strong>
            <div>
              <b>{partners ? "Matching partner profiles" : "Matching profiles available"}</b>
              <small>
                {problem ||
                  (count === null
                    ? "Checking the local panel…"
                    : count === 0
                      ? "You can open the test now. It will appear as people join and qualify."
                      : count < Number(goal)
                        ? "AdGlance will keep looking for new matches until your goal is met."
                        : "Matches can choose whether to participate.")}
              </small>
            </div>
          </div>
          <small>
            {paid ? "Only members who opt into Fiber rewards count here. " : ""}All filters must
            match. Members report their own details. We exclude your browser and prior participants
            in this series.
          </small>
        </>
      ) : (
        <p>Create one-time links or run a supervised station on this computer.</p>
      )}
    </section>
  );
}
export function Collection({ study: s }) {
  const [copied, set] = useState(false),
    [error, fail] = useState("");
  const url = s.join || location.origin + "/#panel";
  return (
    <div className="box invite">
      <div className="between">
        <h3>Matching is on</h3>
        <Radio />
      </div>
      <div className="row">
        <b>{s.available} available</b>
        <span>·</span>
        <b>{s.active} in progress</b>
      </div>
      <p>
        {s.active
          ? "Reserved places reopen after a decline or timeout."
          : s.available
            ? "Eligible participants can start from their test list."
            : "Waiting for eligible people. New matches see the test automatically."}
      </p>
      <button
        className="btn small"
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(url);
            set(true);
            setTimeout(() => set(false), 2600);
          } catch {
            fail(url);
          }
        }}
      >
        {copied ? <Check /> : <Copy />}
        {copied ? "Copied" : "Copy panel link"}
      </button>
      {error && (
        <input
          aria-label="Panel address"
          value={error}
          onFocus={(e) => e.target.select()}
          readOnly
        />
      )}
      <small>
        {s.join
          ? "Open on a phone on your trusted Wi-Fi. Keep the link private."
          : "Open in a separate browser profile on this computer. Phone access is off."}
      </small>
      <details className="join-help">
        <summary>How do people join?</summary>
        <small>
          Participants opt in and list the products they use. This link opens the panel without
          showing your brief. Recruit through a relevant community with permission. There’s no
          built-in audience.
        </small>
        {!s.join && (
          <small>
            For phones on a trusted network, see the Wi-Fi instructions in README.md. The current
            address only works on this computer.
          </small>
        )}
      </details>
    </div>
  );
}
export function Recruitment({ study: s, finished, busy, send }) {
  const [name, setName] = useState(""),
    [copied, setCopied] = useState(""),
    [manual, setManual] = useState("");
  if (finished && !s.sources.length) return null;
  async function add(e) {
    e.preventDefault();
    if (await send("source", { name: name.trim() })) setName("");
  }
  async function copy(group) {
    const url = (s.join || location.origin + "/#panel") + "/" + group.code;
    setManual("");
    try {
      await navigator.clipboard.writeText(url);
      setCopied(group.code);
      setTimeout(() => setCopied(""), 2600);
    } catch {
      setManual(url);
    }
  }
  return (
    <section className="recruitment noprint">
      <div className="between">
        <h3>
          <Users />
          Recruitment by group
        </h3>
        <span className="label">{s.join ? "Trusted Wi-Fi" : "This computer only"}</span>
      </div>
      {!finished && (
        <>
          <p>
            Give each community its own panel link. See which groups bring in people who fit your
            brief. A link records where new sign-ups came from. It doesn’t verify membership.
          </p>
          <form onSubmit={add} className="row">
            <input
              aria-label="Group name"
              placeholder="Group name, e.g. Saturday food club"
              maxLength={48}
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
            <button
              className="btn small quiet"
              disabled={!name.trim() || busy || s.sources.length >= 20}
            >
              <Plus />
              Create group link
            </button>
          </form>
        </>
      )}
      {s.sources.length > 0 && (
        <>
          <div className="source-head">
            <span>Group</span>
            <span>Joined</span>
            <span>Match</span>
            <span>Finished</span>
          </div>
          {s.sources.map((g) => (
            <div className="source-line" key={g.code}>
              <strong>{g.name}</strong>
              <b>{g.joined}</b>
              <b>{g.matched}</b>
              <b>{g.completed}</b>
              {!finished && (
                <button className="link" onClick={() => copy(g)}>
                  <Copy />
                  {copied === g.code ? "Copied" : "Copy group link"}
                </button>
              )}
            </div>
          ))}
          {manual && (
            <input
              aria-label="Private group link"
              readOnly
              value={manual}
              onFocus={(e) => e.target.select()}
            />
          )}
          <small>
            Joined and Match count current profiles from this link. Finished counts submitted
            responses, including those from people who later left. Existing members can take a
            matching test without joining a group.
          </small>
        </>
      )}
    </section>
  );
}
function Profile({
  guest,
  community,
  publisher,
  saved,
  onSave,
  cancel,
  remove,
  busy,
  expired,
  source,
}) {
  const [data, set] = useState(saved || empty);
  const toggle = (x) =>
    set({
      ...data,
      topics: data.topics.includes(x) ? data.topics.filter((t) => t !== x) : [...data.topics, x],
    });
  return (
    <div className="panel-layout">
      <div className="panel-guide">
        <span className="label">For participants</span>
        <h1>
          {saved ? (
            "Your profile"
          ) : (
            <>
              Give your <em>first impression.</em>
            </>
          )}
        </h1>
        <p className="sub">
          {expired
            ? "Your profile is over 30 days old. Confirm your recent activity to get new matches."
            : "See an ad for five seconds. Tell the business what you remember. Forgetting the offer helps them improve it, too."}
        </p>
        <div className="guide-row">
          <Clock />
          <div>
            <b>About a minute</b>
            <small>
              Choose from tests that match your profile. Skip any test you don’t want to take.
            </small>
          </div>
        </div>
        <div className="guide-row">
          <ShieldCheck />
          <div>
            <b>{community ? "Volunteer pilot" : "Local research only"}</b>
            <small>
              Businesses see match counts and answers. A narrow filter may reveal traits. Paid
              campaigns require a compatible Fiber devnet receiver. Test CKB has no cash value.
            </small>
          </div>
        </div>
        {community && (
          <div className="guide-row">
            <Users />
            <div>
              <b>One signup for future studies</b>
              <small>
                We record the channel you came from. Joining doesn’t guarantee a test. Check back in
                this browser for invitations. You can opt out in your profile.
              </small>
            </div>
          </div>
        )}
      </div>
      <form
        className="box panel-form"
        onSubmit={(e) => {
          e.preventDefault();
          onSave(data);
        }}
      >
        <h3>{saved ? "Update your preferences" : "Find tests for you"}</h3>
        <Filters participant data={data} set={set} />
        <fieldset>
          <legend>What have you bought or used in the past 30 days?</legend>
          <div className="topics">
            {categories.map((x) => (
              <button
                type="button"
                key={x}
                aria-pressed={data.topics.includes(x)}
                onClick={() => toggle(x)}
              >
                {data.topics.includes(x) && <Check />}
                {x}
              </button>
            ))}
          </div>
          <small>Choose all that apply, or leave blank for general tests.</small>
        </fieldset>
        {publisher && !saved && (
          <label className="tick">
            <input type="checkbox" required />I agree to credit {publisher} as my signup source for
            future partner tests. They can see totals and earn 0.20 test CKB per paid partner
            response.
          </label>
        )}
        {!guest && (
          <label className="tick">
            <input
              type="checkbox"
              checked={!!data.fiber}
              onChange={(e) => set({ ...data, fiber: e.target.checked })}
            />
            Include paid devnet tests. Standard tests need my own Fiber invoice. Partner demos use
            local receivers only.
          </label>
        )}
        {source && !saved && (
          <small>
            This invitation tracks sign-ups, matches and completions by group. Your profile can also
            match other tests on this host.
          </small>
        )}
        <label className="tick">
          <input type="checkbox" required />
          I’m 18 or older and agree to store these details on{" "}
          {community ? "the AdGlance pilot server" : "the host computer"} to match me with tests.
        </label>
        <button className="btn" disabled={busy}>
          {saved ? "Save profile" : "Join the panel"} <ArrowRight />
        </button>
        <small>
          Use this browser to return. You can remove your profile here. Answers already submitted
          stay in the business report.
        </small>
        {saved && (
          <div className="between">
            <button type="button" className="link" disabled={busy} onClick={cancel}>
              Cancel
            </button>
            <button type="button" className="link danger" disabled={busy} onClick={remove}>
              Leave panel
            </button>
          </div>
        )}
      </form>
    </div>
  );
}
export function Panel({ guest, community, code, source, publisher }) {
  const [publisherName, identify] = useState("");
  const originTag = new URLSearchParams(location.search).get("via");
  const via = ["directory", "community", "newsletter", "meetup"].includes(originTag)
    ? originTag
    : "direct";
  const [data, set] = useState(),
    [editing, edit] = useState(false),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [v, refresh] = useState(0);
  useEffect(() => {
    let alive = true,
      timer;
    async function get() {
      try {
        if (code) {
          await api("join", { code });
          if (alive) location.replace("#panel" + (source ? "/" + source : ""));
          return;
        }
        const r = await api("panel");
        if (publisher && !r.profile) {
          const p = await api("panel/partner/" + publisher);
          if (alive) identify(p.name);
        }
        if (alive) {
          set(r);
          fail("");
        }
      } catch (e) {
        if (alive) fail(e.message);
      }
      if (alive) timer = setTimeout(get, 3000);
    }
    if (!busy && !editing) get();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [v, editing, busy, code]);
  async function send(action, body = {}) {
    wait(true);
    fail("");
    try {
      const r = await api("panel/" + action, body);
      if (action === "claim") location.replace("#respond/" + r.invite);
      else if (source || publisher) location.replace("#panel");
      else {
        set(r);
        edit(false);
        scrollTo(0, 0);
      }
    } catch (e) {
      fail(e.message);
      scrollTo(0, 0);
    } finally {
      wait(false);
    }
  }
  function remove() {
    if (
      confirm("Remove your profile and stop matching? Submitted responses stay with their tests.")
    )
      send("leave");
  }
  const member = data?.profile;
  return (
    <article className="wrap inner narrow participant-panel">
      {error && <div role="alert">{error}</div>}
      {!data ? (
        !error && <p>Opening your panel…</p>
      ) : !member || editing ? (
        <Profile
          publisher={publisherName}
          guest={guest}
          community={community}
          saved={member}
          source={source}
          expired={data.expired}
          busy={busy}
          cancel={() => edit(false)}
          remove={remove}
          onSave={(p) =>
            send("save", {
              ...p,
              ...(publisher && !member ? { publisher, partnerConsent: true } : {}),
              source: source || "",
              ...(community ? { via, consent: true } : {}),
            })
          }
        />
      ) : (
        <>
          <div className="between">
            <h1>
              Your <em>tests</em>
            </h1>
            <button
              className="btn quiet small"
              disabled={!!data.reserved || busy}
              onClick={() => edit(true)}
            >
              <Settings2 />
              Edit profile
            </button>
          </div>
          <p className="sub">
            AdGlance finds tests for you. The ad stays hidden until the timer starts.
          </p>
          {publisher && (
            <p className="note">Your existing membership keeps its original signup source.</p>
          )}
          <Alerts member={member} offers={data.offers} />
          <div className="panel-layout dashboard">
            <section>
              <div className="between">
                <h3>{data.reserved ? "Your reserved test" : "Available now"}</h3>
                <button className="link" onClick={() => refresh((n) => n + 1)}>
                  <RefreshCw />
                  Refresh
                </button>
              </div>
              {data.expired && !data.reserved ? (
                <div className="blank">
                  <h3>Ready for a fresh match?</h3>
                  <p>Update your activity every 30 days.</p>
                  <button className="link" onClick={() => edit(true)}>
                    Review profile
                  </button>
                </div>
              ) : data.reserved ? (
                <div className="offer">
                  <b>You have a place until {stamp(data.reserved.expiresAt)}.</b>
                  <a className="btn small" href={"#respond/" + data.reserved.invite}>
                    Resume test <ArrowRight />
                  </a>
                </div>
              ) : data.offers.length ? (
                data.offers.map((o, i) => (
                  <Offer key={o.key} o={o} index={i} busy={busy} send={send} />
                ))
              ) : (
                <div className="blank">
                  <ScanEye />
                  <h3>No matches right now</h3>
                  <p>
                    New tests appear here automatically when you qualify. Each ad series is shown
                    only once.
                  </p>
                  {!guest && !community && (
                    <small>
                      Tests created in this browser are excluded. For a walkthrough, use a separate
                      browser profile.
                    </small>
                  )}
                </div>
              )}
            </section>
            <aside className="box pale">
              <span className="label">Your profile</span>
              <h3>{[member.city, member.age, member.gender].filter(Boolean).join(" · ")}</h3>
              <p>{member.topics.join(", ") || "General tests only"}</p>
              <hr />
              <div className="between">
                <b>Completed</b>
                <b>{data.history.length}</b>
              </div>
              {data.history.map((h, i) => (
                <div className="record" key={i}>
                  <CircleCheck />
                  {stamp(h.date)}
                  <small>
                    {h.split
                      ? "0.70 test CKB · demo"
                      : h.personal
                        ? "1 test CKB"
                        : h.paid
                          ? "Node demo"
                          : "Unpaid"}
                  </small>
                </div>
              ))}
              <small>Only confirmed rewards appear here. Test CKB has no cash value.</small>
            </aside>
          </div>
        </>
      )}
    </article>
  );
}
