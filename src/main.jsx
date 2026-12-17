import { createRoot } from "react-dom/client";
import { useState, useEffect, useRef } from "react";
import {
  Plus,
  ArrowRight,
  ArrowUpRight,
  ChevronRight,
  ImageUp,
  Copy,
  Download,
  Printer,
  ArrowLeft,
  Check,
  X,
  Users,
  BarChart3,
  Repeat2,
  Eye,
  Trash2,
  ExternalLink,
  Clock,
  Wallet,
  CheckCircle2,
} from "lucide-react";
import { Header, Home, Fiber, Pricing } from "./site";
import { Player } from "./player";
import { api, stats, actions, pct, complete, closed, csv, save, jpeg } from "./core";
import { Audience, Collection, Recruitment, Panel, blankTarget } from "./panel";
import { Operations, LiveCampaign, Delivery } from "./dispatch";
import "./style.css";
import "./panel.css";
import { Demo } from "./demo";
import "./demo.css";
import { Rewards } from "./rewards";
import "./rewards.css";
import { Partners, ShareLedger } from "./partners";
import { Amounts, Evidence } from "./review";
import { allocation, settled, stamp, units } from "./core";
import "./review.css";

const img = (id) => "/api/studies/" + id + "/image";
function useRead(path, delay = 0) {
  const [data, set] = useState(),
    [error, fail] = useState(""),
    [version, refresh] = useState(0);
  useEffect(() => {
    if (!path) return;
    let alive = true,
      timer;
    const get = async () => {
      try {
        const res = await api(path);
        if (alive) {
          set(res);
          fail("");
        }
      } catch (e) {
        if (alive) fail(e.message);
      }
      if (alive && delay) timer = setTimeout(get, delay);
    };
    get();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [path, version]);
  return [data, error, () => refresh((x) => x + 1)];
}
function Notice({ text }) {
  return text ? <div role="alert">{text}</div> : null;
}
function Back() {
  return (
    <a className="link back" href="#tests">
      <ArrowLeft />
      My tests
    </a>
  );
}
function New({ status, prior, partnerStart, offline }) {
  const [partners, choosePartners] = useState(!!partnerStart);
  const [prev, issue] = useRead(prior ? "studies/" + prior : null);
  const [fields, update] = useState({
    title: "",
    offer: "",
    audience: "",
    action: "",
    goal: partnerStart ? 3 : 5,
    paid: partnerStart ? !!status.lab : true,
  });
  const [target, match] = useState(blankTarget);
  const [image, show] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const change = (k, v) => update((f) => ({ ...f, [k]: v }));
  useEffect(() => {
    if (prev) {
      choosePartners(!!prev.partners);
      match(prev.target || null);
      update({
        title: (prev.title + " · V2").slice(0, 80),
        offer: prev.offer,
        action: prev.action,
        audience: prev.audience,
        goal: prev.goal,
        paid: !!prev.paid,
      });
    }
  }, [prev]);
  const prop = (k) => ({
    required: true,
    value: fields[k],
    onChange: (e) => change(k, e.target.value),
  });
  const live = status.ready && status.network === "devnet";
  async function choose(file, sample = false) {
    if (!file && !sample) return;
    fail("");
    wait(true);
    try {
      const blob = sample ? await (await fetch("./soda.png")).blob() : file;
      const encoded = await jpeg(blob);
      if (sample) {
        match((t) => t && { ...t, topic: "Food & drink" });
        update((f) => ({
          ...f,
          title: "Pippa spring campaign",
          offer: "20% off the first box of strawberry soda",
          action: "Shop now",
          audience: "First-time soda customers",
        }));
      }
      show(encoded);
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  async function submit(e) {
    e.preventDefault();
    wait(true);
    fail("");
    try {
      const r = await api("studies", {
        ...fields,
        ...(target ? { target, automatic: true, partners } : {}),
        goal: Number(fields.goal),
        image,
        prior: prior || "",
      });
      location.hash = "test/" + r.id;
    } catch (e) {
      fail(e.message);
      wait(false);
    }
  }
  if (prior && !prev) return <div className="wrap inner">{issue || "Opening the brief…"}</div>;
  return (
    <article className="wrap inner narrow">
      <Back />
      <h1>{prior ? "Test a revision" : "New campaign"}</h1>
      <p className="sub">
        {prior
          ? "Keep the brief and change the image. Previous participants are excluded."
          : "Show one image for five seconds. Compare what shoppers recall with the offer you enter here."}
      </p>
      <form onSubmit={submit} className="campaign-form">
        <div className="grid">
          <div>
            <h3>1. Choose an ad</h3>
            <label
              className="drop"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                if (!busy) choose(e.dataTransfer.files[0]);
              }}
            >
              {image ? (
                <img src={"data:image/jpeg;base64," + image} alt="Selected ad" />
              ) : (
                <ImageUp />
              )}
              <strong>{image ? "Replace image" : "Drop an image or browse"}</strong>
              <small>JPG, PNG or WebP · Up to 12 MB</small>
              <input
                type="file"
                aria-label="Ad image"
                disabled={busy}
                accept="image/png,image/jpeg,image/webp"
                onChange={(e) => {
                  choose(e.target.files[0]);
                  e.target.value = "";
                }}
              />
            </label>
            {!prior && (
              <button
                type="button"
                className="template"
                disabled={busy}
                onClick={() => choose(null, true)}
              >
                <img src="./soda.png" alt="" />
                <span>
                  Use the sample ad<small>Strawberry soda · brief included</small>
                </span>
                <ChevronRight />
              </button>
            )}
            <p className="hint">
              We resize the image in your browser. Use artwork you have permission to show to
              participants.
            </p>
          </div>
          <div className="fields">
            <h3>2. Write your brief</h3>
            <label>
              Test name
              <input {...prop("title")} maxLength={80} placeholder="Spring promotion" />
            </label>
            {!target && (
              <label>
                Who should see it?
                <input {...prop("audience")} maxLength={100} placeholder="First-time shoppers" />
              </label>
            )}
            <label>
              What should they remember?
              <textarea
                {...prop("offer")}
                maxLength={240}
                rows="2"
                placeholder="The main benefit, price or offer"
              />
            </label>
            <label>
              Intended next step
              <select {...prop("action")}>
                <option value="">Choose the call to action</option>
                {actions.slice(0, -1).map((a) => (
                  <option key={a}>{a}</option>
                ))}
              </select>
            </label>
            <label>
              Response goal (1–{partners && fields.paid ? 3 : 100})
              <input
                type="number"
                min="1"
                max={partners && fields.paid ? 3 : 100}
                {...prop("goal")}
              />
            </label>
          </div>
        </div>
        <Audience
          target={target}
          partners={partners}
          set={(v) => {
            match(v);
            if (!v) choosePartners(false);
            change("paid", !!v);
          }}
          paid={fields.paid}
          goal={fields.goal}
          prior={prior}
        />
        {target && (
          <section className="partner-choice">
            <label className="tick">
              <input
                type="checkbox"
                checked={partners}
                onChange={(e) => {
                  choosePartners(e.target.checked);
                  if (e.target.checked && !status.lab) change("paid", false);
                  else if (e.target.checked && fields.paid && fields.goal === 5 && !prior)
                    change("goal", 3);
                }}
              />
              Use the partner network
            </label>
            <small>
              Only match people who joined through an active publisher card. AdGlance handles
              invitations. A publisher sees aggregate counts and credits, never answers.
            </small>
            {partners && (
              <a className="link" href="#partners">
                How partner payments work <ArrowRight />
              </a>
            )}
          </section>
        )}
        <div className="box funding">
          <h3>4. Choose a reward</h3>
          <p>
            {target
              ? "A completed response triggers the same reward whether the person remembers the offer or misses it."
              : "Direct tests use the two local demonstration nodes. No personal payouts."}
          </p>
          <div className="options">
            <button
              type="button"
              aria-pressed={fields.paid}
              onClick={() => change("paid", true)}
              disabled={partners ? !status.lab : !target && !live}
            >
              {partners ? "1 test CKB · Split" : target ? "1 test CKB · Fiber" : "1 test CKB each"}
            </button>
            <button type="button" aria-pressed={!fields.paid} onClick={() => change("paid", false)}>
              {target ? "Unpaid pilot" : "Unpaid"}
            </button>
          </div>
          {partners && fields.paid ? (
            <div className="note">
              <strong>Up to {Number(fields.goal) || 0} test CKB · No cash value</strong>
              <p>
                Each answer splits 1.00 test CKB between the participant (0.70), publisher (0.20)
                and AdGlance (0.10). The host controls these nodes. Channel fee 0.00.
              </p>
              {Number(fields.goal) > 3 ? (
                <p role="alert">
                  Choose 1–3 answers for the three local participant receivers. Unpaid partner
                  pilots support up to 100.
                </p>
              ) : (
                <>
                  <small>Maximum allocation · test CKB</small>
                  <Amounts value={allocation(true, Number(fields.goal))} />
                  {!status.splitReady && (
                    <p>
                      Waiting for local Fiber channels. Invitations will pause until the channels
                      are ready.
                    </p>
                  )}
                </>
              )}
            </div>
          ) : target && fields.paid ? (
            <div className="note">
              <strong>Maximum {Number(fields.goal) || 0} test CKB · No cash value</strong>
              <p>
                {status.recipients
                  ? "Each person supplies a fresh invoice. AdGlance can pay separate receivers in parallel. Ready channels on this devnet · " +
                    status.routes
                  : "Fiber recipient channels are offline. Launching queues this campaign. No one will be invited until the payment route is ready. Choose Unpaid pilot to test matching now."}
              </p>
              <p>
                1.00 test CKB to the participant per completed response. No publisher, platform or
                channel fees.
              </p>
              {status.lab && (
                <a className="link" href="#rewards">
                  See a three-receiver payment <ArrowRight />
                </a>
              )}
            </div>
          ) : (
            <small>
              {!fields.paid
                ? "Participants see that this test is unpaid before opting in. No money moves."
                : "The host pays its second node 1 test CKB per completed response, up to " +
                  (Number(fields.goal) || 0) +
                  " test CKB plus any channel fees. No AdGlance fee or personal payout."}
            </small>
          )}
        </div>
        <Notice text={error} />
        {offline && (
          <p role="alert">
            Your draft is still here. Wait for the connection to return before launching.
          </p>
        )}
        <div className="end">
          <a href="#tests">Cancel</a>
          <button
            className="btn"
            disabled={
              offline ||
              busy ||
              !image ||
              (!target && fields.paid && !live) ||
              (partners && fields.paid && (!status.lab || Number(fields.goal) > 3))
            }
          >
            {busy ? "Working…" : target ? "Launch campaign" : "Create test"}
            <ArrowRight />
          </button>
        </div>
      </form>
    </article>
  );
}
function List() {
  const [data, err] = useRead("studies", 4000),
    [filter, set] = useState("All");
  const rows = data?.studies.filter(
    (s) => filter === "All" || (filter === "Open") === (!s.closed && s.count < s.goal),
  );
  return (
    <article className="wrap inner narrow">
      <div className="between">
        <h1>My tests</h1>
        <a href="#new" className="btn small">
          <Plus />
          Create test
        </a>
      </div>
      <p className="sub">
        Track participation, review answers and compare your next draft. These tests belong to this
        browser.
      </p>
      <div className="tabs">
        {["All", "Open", "Finished"].map((k) => (
          <button key={k} aria-pressed={k === filter} onClick={() => set(k)}>
            {k}
          </button>
        ))}
      </div>
      <Notice text={err} />
      {!data && !err && <p role="status">Loading your tests…</p>}
      {rows?.length === 0 && (
        <div className="blank">
          <h3>{data.studies.length ? "No tests in this view" : "Start with one image"}</h3>
          <p>
            {data.studies.length
              ? "Choose All to see your other tests."
              : "Set the offer and audience for your first campaign, or try a five-second test yourself."}
          </p>
          {data.studies.length ? (
            <button className="link" onClick={() => set("All")}>
              Show all tests
            </button>
          ) : (
            <a href="#sample" className="link">
              Try a 5-second test <ArrowRight />
            </a>
          )}
        </div>
      )}
      {rows?.map((s) => (
        <a key={s.id} className="item" href={"#test/" + s.id}>
          <img src={img(s.id)} alt="" />
          <span>
            <strong>{s.title}</strong>
            <small>
              {s.target ? "Panel · " : ""}
              {s.audience} · {s.paid ? "Devnet" : "Unpaid"}
            </small>
          </span>
          <b>
            {s.count}/{s.goal}
          </b>
          <span className="tag">
            {s.closed ? "Closed" : s.count === s.goal ? "Complete" : "Open"}
          </span>
          <ChevronRight />
        </a>
      ))}
    </article>
  );
}
const states = {
  funding: "Reserving reward",
  invited: "Ready",
  held: "Reward held",
  checking: "Checking payment",
  settling: "Settling reward",
  cancelling: "Cancelling",
  paid: "Paid",
  returned: "Submitted",
  cancelled: "Cancelled",
  expired: "Expired",
  failed: "Failed",
};
function Invite({ s, session, send, busy }) {
  const [copied, set] = useState(false),
    [manual, fallback] = useState(false);
  const j = session;
  const url = j?.invite ? location.origin + "/#take/" + j.invite : "";
  if (!j)
    return (
      <div className="box invite">
        <h3>Invite a participant</h3>
        <p>
          Choose someone who hasn’t seen the ad. Create a one-time invitation for this computer.
        </p>
        <button className="btn small" disabled={busy} onClick={() => send("seat")}>
          {s.paid ? <Wallet /> : <Users />}
          {s.paid ? "Reserve 1 test CKB" : "Create invitation"}
        </button>
        {!s.paid && s.goal > 1 && (
          <>
            <button
              className="link"
              disabled={busy}
              onClick={() => send("seat", { station: true })}
            >
              Set up a test station <ArrowRight />
            </button>
            <small>
              Let several people take turns in a separate browser profile. Each sees a fresh test.
            </small>
          </>
        )}
        {s.paid && (
          <small>Payment releases on submission. A decline or timeout cancels the hold.</small>
        )}
      </div>
    );
  return (
    <div className="box invite">
      <div className="between">
        <h3>{j.claimed ? "Participant connected" : states[j.state]}</h3>
        <Clock />
      </div>
      {url ? (
        <>
          <p>
            {j.station
              ? "For a shared station, copy the link into a guest browser profile on this computer. Choose Next participant after each answer."
              : "For privacy, open the link in a guest browser profile on this computer. Use a new tab for a walkthrough."}
          </p>
          <div className="row">
            <a className="btn small" target="_blank" rel="noreferrer" href={url}>
              {j.station ? "Open station" : "Open participant"} <ExternalLink />
            </a>
            <button
              className="btn quiet small"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(url);
                  set(true);
                } catch {
                  fallback(true);
                }
              }}
            >
              <Copy />
              {copied ? "Copied" : "Copy link"}
            </button>
          </div>
          {manual && (
            <input
              readOnly
              value={url}
              onFocus={(e) => e.target.select()}
              aria-label="Private link"
            />
          )}
        </>
      ) : (
        <p>
          {j.stage === "viewing"
            ? "The ad is being shown."
            : j.stage === "answer"
              ? "Waiting for an answer."
              : j.claimed && ["invited", "held"].includes(j.state)
                ? "Waiting for the participant to start."
                : "Checking the local payment channel."}
        </p>
      )}
      <small>
        Expires at {stamp(j.expiresAt)} · {s.paid ? "1 test CKB" : "No payment"}
      </small>
      {["invited", "held"].includes(j.state) && (
        <button
          className="link"
          disabled={busy}
          onClick={() => {
            if (confirm("Close this invitation?")) send("cancel", { job: j.id });
          }}
        >
          Cancel invitation
        </button>
      )}
      <Notice text={j.error} />
    </div>
  );
}
function Report({ s, prev }) {
  const { n, graded, hit, action, both, feedback } = stats(s);
  const before = prev && stats(prev);
  const scores = [
    ["Offer recalled", hit, graded, before?.hit, before?.graded],
    ["Next step identified", action, n, before?.action, before?.n],
    ["Both understood", both, graded, before?.both, before?.graded],
  ];
  return (
    <section className="summary">
      <div className="between">
        <h2>Recall report</h2>
        <div className="row noprint">
          <button
            className="link"
            disabled={!n}
            onClick={() => save("adglance-responses.csv", csv(s))}
          >
            <Download />
            CSV
          </button>
          <button className="link" disabled={!n} onClick={() => window.print()}>
            <Printer />
            Print / PDF
          </button>
        </div>
      </div>
      {!graded && (
        <p className="pending-score">
          Score the answers below to measure offer recall and how many readers understood both
          parts.
        </p>
      )}
      <div className={"scores" + (!graded ? " single-score" : "")}>
        {scores
          .filter(([, num, d]) => d > 0)
          .map(([t, num, d, x, y]) => (
            <div className="box" key={t}>
              <span>{t}</span>
              <strong>{pct(num, d)}</strong>
              <div className="meter">
                <i style={{ width: pct(num, d) }} />
              </div>
              <small>
                {num} of {d} {t === "Next step identified" ? "responses" : "scored"}
              </small>
              {before && (
                <small>
                  Earlier test · {pct(x, y)} ({x}/{y})
                </small>
              )}
            </div>
          ))}
      </div>
      <div className="note">
        {!!graded && <strong>{feedback}</strong>}
        <p>
          {n < 10 ? "Small sample. " : ""}These results describe this group only. They don’t predict
          sales or clicks.
        </p>
      </div>
      {prev && (
        <a href={"#test/" + prev.id} className="link">
          Compare with {prev.title} <ArrowUpRight />
        </a>
      )}
    </section>
  );
}
function CopyReference({ value }) {
  const [result, set] = useState("");
  return (
    <>
      <button
        className="link"
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(value);
            set("Copied");
          } catch {
            set("manual");
          }
        }}
      >
        {result === "Copied" ? result : "Copy full reference"}
      </button>
      {result === "manual" && (
        <input
          aria-label="Full local reference"
          readOnly
          value={value}
          onFocus={(e) => e.target.select()}
        />
      )}
    </>
  );
}
function Receipt({ j }) {
  const fields = [
    "network",
    "state",
    "amount",
    "invoiceStatus",
    "payerStatus",
    "fee",
    "editorBefore",
    "editorAfter",
    "reviewerBefore",
    "reviewerAfter",
  ];
  if (j.shares)
    return (
      <details>
        <summary>
          Partner split · {states[j.state]} · Started {stamp(j.createdAt)}
        </summary>
        <ShareLedger rows={j.shares} />
        <small>
          Test CKB per channel. Local receivers only. The answer unlocks after all three payments
          are verified.
        </small>
      </details>
    );
  const amount = (x) => (x == null ? "Unconfirmed" : units(x) + " test CKB");
  return (
    <details>
      <summary>
        {states[j.state]} · Started {stamp(j.createdAt)}
      </summary>
      {j.error && <p role="status">{j.error}</p>}
      {j.paymentHash && (
        <div className="reference">
          <small>Local reference</small>
          <code>
            {j.paymentHash.slice(0, 8)}…{j.paymentHash.slice(-6)}
          </code>
          <CopyReference value={j.paymentHash} />
        </div>
      )}
      <p>
        Sender · {j.payerStatus || "Pending"} /{" "}
        {j.personal ? "Participant invoice" : "Invoice · " + (j.invoiceStatus || "Pending")}
      </p>
      <p>
        Owner {amount(j.editorBefore)} → {amount(j.editorAfter)}
        <br />
        {j.personal ? "Remote side of channel" : "Receiver node"} {amount(j.reviewerBefore)} →{" "}
        {amount(j.reviewerAfter)}
        <br />
        Fee · {amount(j.fee)}
      </p>
      {!j.personal &&
        j.reviewerAfter != null &&
        ["paid", "cancelled", "expired"].includes(j.state) && (
          <button
            className="link"
            onClick={() =>
              save(
                "adglance-receipt.json",
                JSON.stringify(Object.fromEntries(fields.map((k) => [k, j[k]])), null, 2),
                "application/json",
              )
            }
          >
            <Download />
            Download receipt
          </button>
        )}
      {j.personal && (
        <small>Sender-side confirmation only. The participant controls the receiving node.</small>
      )}
    </details>
  );
}
function Study({ id }) {
  const path = "studies/" + id;
  const [s, err, reload] = useRead(path, 1800);
  const [prev] = useRead(s?.prior ? "studies/" + s.prior : null, 10000);
  const [problem, fail] = useState(""),
    [busy, wait] = useState(false);
  if (!s)
    return (
      <article className="wrap inner narrow">
        <Back />
        <p>{err || "Opening test…"}</p>
      </article>
    );
  const totals = settled(s.jobs);
  const { n, rows, graded } = stats(s),
    active = s.jobs.find((j) => !closed(j)),
    finished = s.closed || n >= s.goal;
  async function send(action, data = {}) {
    wait(true);
    fail("");
    try {
      await api(path + "/" + action, data);
      if (action === "delete") location.hash = "tests";
      else reload();
      return true;
    } catch (e) {
      fail(e.message);
      return false;
    } finally {
      wait(false);
    }
  }
  return (
    <article className="wrap inner narrow study">
      <Back />
      <div className="between">
        <h1>{s.title}</h1>
        <span className="tag">
          {finished ? "Finished" : "Open"} · {s.paid ? "Fiber devnet" : "Unpaid"}
        </span>
      </div>
      <p className="sub">
        {n} of {s.goal} responses · {graded} scored
      </p>
      <div className="brief">
        <img src={img(id)} alt="Ad under test" />
        <div>
          <span className="label">Your brief</span>
          <h3>{s.offer}</h3>
          <p>
            <b>Audience</b> · {s.audience}
          </p>
          <p>
            <b>Next step</b> · {s.action}
          </p>
        </div>
        {!finished ? (
          s.automatic ? (
            <LiveCampaign study={s} />
          ) : s.target ? (
            <Collection study={s} />
          ) : (
            <Invite s={s} session={active} send={send} busy={busy} />
          )
        ) : (
          <div className="box invite">
            <CheckCircle2 />
            <h3>Collection finished</h3>
            <p>Score your replies and compare the next draft with this one.</p>
            <a className="link" href={"#new/" + id}>
              Test a revision <Repeat2 />
            </a>
          </div>
        )}
      </div>
      <Notice text={problem || err} />
      {problem && n > 0 && <p role="status">Check the latest result before trying again.</p>}
      {s.automatic ? (
        <Delivery study={s} />
      ) : (
        s.target && <Recruitment study={s} finished={finished} busy={busy} send={send} />
      )}
      {n ? (
        <Report s={s} prev={prev} />
      ) : (
        prev && (
          <div className="note">
            <strong>Earlier test · {stats(prev).n} responses</strong>
            <p>Comparison starts with your first new answer.</p>
            <a href={"#test/" + prev.id} className="link">
              Review {prev.title} <ArrowUpRight />
            </a>
          </div>
        )
      )}
      <section className="answers">
        <h2>What people remembered</h2>
        {n > 0 && (
          <p className="noprint">
            Clear means the main promise came through. Choose Partial for an incomplete offer or
            Missed if it was absent. Scoring never changes a reward.
          </p>
        )}
        {!n && <p className="blank">Answers will appear here as participants finish.</p>}
        {n > 0 && (
          <div className="review-grid real-review">
            <figure className="artwork">
              <div className="poster">
                <img src={img(id)} alt="Ad under review" />
              </div>
              <figcaption>
                <small>Offer to remember</small>
                <b>{s.offer}</b>
                <span>Intended action · {s.action}</span>
              </figcaption>
            </figure>
            <div>
              {rows.map((j, i) => (
                <div className="reply" key={j.id}>
                  <Evidence
                    j={j}
                    intended={s.action}
                    who={
                      "Participant " +
                      (i + 1) +
                      " · " +
                      (j.network === "devnet" ? "Devnet settled" : "Unpaid")
                    }
                    busy={busy}
                    grade={(grade) => send("grade", { job: j.id, grade })}
                  />
                  {j.shares && (
                    <small>
                      Paid on devnet · {units(settled([j]).total)} test CKB including{" "}
                      {units(settled([j]).platform)} for AdGlance
                    </small>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
        {s.jobs.some((j) => closed(j) && !complete(j)) && (
          <small>
            {s.jobs.filter((j) => closed(j) && !complete(j)).length} closed without a response ·
            excluded from scores
          </small>
        )}
      </section>
      {s.paid && (
        <section className="answers">
          <h2>Fiber receipts</h2>
          <div className="receipt-summary">
            <b>Confirmed transfers · test CKB</b>
            <Amounts value={totals} direct={!s.target} />
            <small>
              Only confirmed amounts are included.{" "}
              {s.partners
                ? "A split can settle in stages. Answers unlock after all three payments confirm."
                : "Any channel fees are listed on the receipt."}{" "}
              No cash value.
            </small>
          </div>
          {s.partners ? (
            <p>
              {s.jobs.flatMap((j) => j.shares || []).filter((p) => p.status === "paid").length} of{" "}
              {s.goal * 3} invoices confirmed · {n} fully settled responses · {s.goal} test CKB
              maximum.
            </p>
          ) : (
            <p>
              {s.jobs.filter((j) => j.state === "paid").length} test CKB confirmed for responses ·
              maximum {s.goal} plus any channel fees.
            </p>
          )}
          {s.jobs
            .filter((j) => j.shares || j.paymentHash || j.personal)
            .map((j) => (
              <Receipt j={j} key={j.id} />
            ))}
        </section>
      )}
      <div className="between controls">
        {!finished && (
          <button
            className="link"
            disabled={busy || !!active}
            onClick={() => {
              if (confirm("Finish collecting responses early? This can’t be undone."))
                send("close");
            }}
          >
            Finish test
          </button>
        )}
        {!finished && n > 0 && (
          <a href={"#new/" + id} className="link">
            Test a revision <Repeat2 />
          </a>
        )}
        {!s.paid && !active && (
          <button
            className="link danger"
            disabled={busy}
            onClick={() => {
              if (
                confirm(
                  "Delete this unpaid test, image and all its responses? This can’t be undone.",
                )
              )
                send("delete");
            }}
          >
            <Trash2 />
            Delete test
          </button>
        )}
      </div>
    </article>
  );
}
function App() {
  const [hash, set] = useState(location.hash);
  const [page, id, source] = (hash.slice(1) || "home").split("/");
  const [status, connectionError] = useRead(page === "sample" ? null : "status", 7000);
  useEffect(() => {
    const change = () => set(location.hash);
    addEventListener("hashchange", change);
    return () => removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    document.title =
      ({
        partners: "Partners",
        rewards: "Fiber payments",
        demo: "Scale demo",
        new: "Create test",
        tests: "My tests",
        test: "Report",
        take: "Participant",
        sample: "Sample",
        operations: "Operations",
        panel: "Participant panel",
        pricing: "Pricing",
        fiber: "Why Nervos",
      }[page] || "Five-second ad tests") + " · AdGlance";
    document.querySelector("main")?.focus({ preventScroll: true });
    if (page === "partners" && id === "evidence") {
      const target = document.getElementById("evidence");
      target?.focus({ preventScroll: true });
      target?.scrollIntoView();
    } else if (page === "how") document.getElementById("how")?.scrollIntoView();
    else scrollTo(0, 0);
  }, [hash, !!status]);
  if ((page === "take" || page === "respond") && !id)
    return (
      <main className="wrap inner">
        <h1>Incomplete invitation</h1>
        <p>Open your original private link or return to your inbox.</p>
        <a href="#panel" className="link">
          Back to my tests
        </a>
      </main>
    );
  if (page === "take" || page === "respond" || page === "sample")
    return <Player key={hash} panel={page === "respond"} token={page === "sample" ? null : id} />;
  if (!status)
    return (
      <main className="wrap inner" role="status">
        {connectionError ? (
          <>
            <h1>Connection unavailable</h1>
            <p>Check the local service. We’ll reconnect automatically.</p>
            <a className="link" href="#sample">
              Try a 5-second test <ArrowRight />
            </a>
          </>
        ) : (
          "Connecting to AdGlance…"
        )}
      </main>
    );
  if (page === "partner" || page === "panel" || page === "join" || !status.owner)
    return (
      <>
        <Header page="panel" guest={!status.owner} />
        <main>
          <Panel
            key={hash}
            publisher={page === "partner" ? id : null}
            community={status.community}
            guest={!status.owner && !status.community}
            source={
              status.community ? null : page === "join" ? source : page === "panel" ? id : null
            }
            code={page === "join" && !status.community ? id : null}
          />
        </main>
      </>
    );
  return (
    <>
      <Header page={page} />
      {connectionError && (
        <p className="wrap notice" role="status">
          Connection interrupted. Showing the last known status while reconnecting.
        </p>
      )}
      <main tabIndex={-1}>
        {page === "partners" ? (
          <Partners status={status} manage={id === "manage"} />
        ) : page === "rewards" ? (
          <Rewards status={status} />
        ) : page === "demo" ? (
          <Demo status={status} />
        ) : page === "operations" ? (
          <Operations />
        ) : page === "tests" ? (
          <List />
        ) : page === "test" ? (
          <Study key={id} id={id} />
        ) : page === "new" ? (
          <New
            key={id}
            offline={!!connectionError}
            partnerStart={id === "partners"}
            prior={id === "partners" ? null : id}
            status={status || {}}
          />
        ) : page === "pricing" ? (
          <Pricing />
        ) : page === "fiber" ? (
          <Fiber status={status || {}} />
        ) : (
          <Home />
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
