import { useEffect, useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  Code2,
  Copy,
  Download,
  Pause,
  Play,
  Plus,
  Radio,
  Users,
} from "lucide-react";
import { api, jpeg, save, stamp as when, units as balance } from "./core";
import "./partners.css";

const units = (n) => (n === 0 ? "0" : balance(n));
const shares = [
  ["Participant", "0.70", "Completes the test"],
  ["Partner", "0.20", "Introduces the member"],
  ["AdGlance", "0.10", "Runs the campaign"],
];

function Allocation() {
  return (
    <div className="allocation">
      <div className="between">
        <strong>Per completed answer</strong>
        <span className="label">Fiber devnet</span>
      </div>
      <div className="allocation-body">
        <div className="ring" aria-hidden="true">
          <span>
            <b>1</b>test CKB
          </span>
        </div>
        <div className="legend">
          {shares.map(([name, value, desc]) => (
            <div key={name}>
              <i />
              <div>
                <b>{name}</b>
                <small>{desc}</small>
              </div>
              <strong>{value}</strong>
            </div>
          ))}
        </div>
      </div>
      <small>Test CKB has no cash value. A decline or timeout pays zero.</small>
    </div>
  );
}

export function ShareLedger({ rows }) {
  return (
    <div className="ledger share-ledger">
      <div className="ledger-head">
        <span>Recipient</span>
        <span>Sender balance</span>
        <span>Receiver balance</span>
        <span>Test CKB</span>
      </div>
      {rows.map((p) => (
        <div className="ledger-row" key={p.role}>
          <div>
            <b>{p.role}</b>
            <small>{p.reference || "Awaiting receipt"}</small>
          </div>
          {["sender", "receiver"].map((side) => (
            <div key={side}>
              <small>{side === "sender" ? "Sender" : "Receiver"}</small>
              {p.status === "paid" ? (
                <>
                  {balance(p[side + "Before"])} <ArrowRight /> {balance(p[side + "After"])}
                </>
              ) : (
                "—"
              )}
            </div>
          ))}
          {p.status === "paid" ? (
            <b>
              <Check />+{balance(p.amount)}
            </b>
          ) : (
            <span>
              {p.status === "checking"
                ? "Checking"
                : p.status === "failed"
                  ? "Review"
                  : p.status === "reserved"
                    ? "Reserved"
                    : "Closed"}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

function LiveSplit({ status }) {
  const [state, set] = useState(),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const [choice, select] = useState(1),
    [connection, offline] = useState("");
  useEffect(() => {
    if (!status.lab || busy) return;
    let live = true,
      timer;
    async function read() {
      try {
        const r = await api("partner-lab");
        if (live) {
          set(r);
          offline("");
        }
      } catch (e) {
        if (live) offline(e.message);
      }
      if (live) timer = setTimeout(read, 650);
    }
    read();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [status.lab, busy]);
  async function run() {
    wait(true);
    fail("");
    try {
      const image = await jpeg(await (await fetch("./soda.png")).blob());
      set(
        await api("partner-lab", { responses: 3, shares: [70000000, 20000000, 10000000], image }),
      );
      select(1);
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  const working = busy || state?.running,
    r = state?.last;
  return (
    <section className="split-demo" id="evidence" aria-label="Fiber payment evidence" tabIndex={-1}>
      <div className="between">
        <h2>One campaign, three readers</h2>
        <span className={"tag " + (status.splitReady ? "ok" : "")}>
          <Radio />
          {status.splitReady ? "5 receivers ready" : "Split offline"}
        </span>
      </div>
      <div className="partner-run">
        <div>
          <h3>{working ? state?.stage || "Starting…" : "The Lunch Club"}</h3>
          <p>
            Start a new local test with three scripted responses and one decline. This sends 3.00
            test CKB across nine invoices. No cash value or channel fees.
          </p>
        </div>
        {status.lab ? (
          <button
            className="btn small"
            disabled={!state || working || state.failed || !status.splitReady || !!connection}
            onClick={run}
          >
            <Play />
            {working ? "Verifying…" : "Split 3 test CKB"}
          </button>
        ) : (
          <a href="#fiber" className="link">
            Payment setup <ArrowRight />
          </a>
        )}
      </div>
      <div role="status" className="partner-progress">
        {working
          ? "Results update after all nine invoices settle."
          : !status.lab
            ? "This workspace has no partner payments. You can still collect unpaid responses."
            : !status.splitReady
              ? "Waiting for three participant channels and two service channels."
              : ""}
      </div>
      {(connection || error) && <div role="alert">{connection || error}</div>}
      {status.lab && !connection && !working && !r && !state?.failed && (
        <p role="status">
          {state
            ? "No previous run. Start a split to see confirmed receipts here."
            : "Checking for recorded receipts…"}
        </p>
      )}
      {state?.failed && (
        <p role="alert">
          Lab paused. Verify the original invoices and balances before starting another run.
        </p>
      )}
      {r && (
        <div className="reward-log">
          <div className="between">
            <h3>Recorded campaign · Fiber devnet</h3>
            <button
              className="link"
              onClick={() =>
                save(
                  "adglance-partner-receipts.json",
                  JSON.stringify(r, null, 2),
                  "application/json",
                )
              }
            >
              <Download />
              Save evidence
            </button>
          </div>
          <small>
            {when(r.completedAt)} · FNN {r.version} · {r.receipts.length} paid invoices · Fee{" "}
            {balance(r.fees)} test CKB
          </small>
          <div className="reward-stats">
            {[
              ["Participants", r.totals.participant],
              ["Publisher", r.totals.partner],
              ["AdGlance", r.totals.platform],
              ["Total paid", r.total],
            ].map(([k, n]) => (
              <div key={k}>
                <small>{k}</small>
                <strong>
                  {(n / 1e8).toFixed(2)} <span>test CKB</span>
                </strong>
              </div>
            ))}
          </div>
          <div className="row receipt-pick" aria-label="Choose a response">
            {[1, 2, 3].map((n) => (
              <button
                key={n}
                className="btn quiet small"
                aria-pressed={choice === n}
                onClick={() => select(n)}
              >
                Reader {n}
              </button>
            ))}
          </div>
          <ShareLedger rows={r.receipts.filter((p) => p.reader === choice)} />
          <small>
            Reader {choice} · Balances in test CKB. All three readers reserved together.{" "}
            {r.overlappingReaderSends ? "Their payment requests overlapped. " : ""}The decline and
            three repeated submissions moved zero.
          </small>
          <small>
            Verified on the local devnet with scripted readers. Publisher and platform payments each
            use a separate queue. This run stays out of your placements.
          </small>
        </div>
      )}
    </section>
  );
}

function Placement({ card: c, site, base, onSwitch, busy }) {
  const [copied, set] = useState("");
  const src = base + "/partner-card/" + c.code;
  const embed =
    '<iframe title="AdGlance research" src="' +
    src +
    '" width="100%" height="370" style="border:0" referrerpolicy="no-referrer"></iframe>';
  async function copy(value, label) {
    try {
      await navigator.clipboard.writeText(value);
      set(label + " copied");
    } catch {
      set("Select and copy the text below.");
    }
  }
  return (
    <div className="publisher-row">
      <div className="between">
        <h3>{c.name}</h3>
        <button className="link" disabled={busy} onClick={() => onSwitch(c)}>
          {c.active ? (
            <>
              <Pause />
              Pause placement
            </>
          ) : (
            <>
              <Play />
              Resume placement
            </>
          )}
        </button>
      </div>
      <div className="reward-stats">
        {[
          ["Active members", c.joined],
          ["In progress", c.inProgress],
          ["Completed", c.completed],
          ["Partner credits", units(c.earned)],
        ].map(([k, n], i) => (
          <div key={k}>
            <small>{k}</small>
            <strong>
              {n}
              {i === 3 && <span> test CKB</span>}
            </strong>
          </div>
        ))}
      </div>
      {c.pending > 0 && <p role="status">{c.pending} partner payments awaiting confirmation.</p>}
      <div className="publish-tools">
        <div>
          <b>
            <Code2 /> Signup card
          </b>
          <p>
            {!c.active
              ? "Paused. Existing reservations can finish. New signups and matching through this placement are off."
              : site
                ? "Allowed publisher site · " + site
                : "Private preview on this computer. Open the card in a separate browser profile to try signup. Self-referrals are excluded."}
          </p>
          {c.active && (
            <>
              <div className="row">
                <button className="link" onClick={() => copy(src, "Address")}>
                  <Copy />
                  Copy card address
                </button>
                <button className="link" onClick={() => copy(embed, "Embed code")}>
                  <Code2 />
                  Copy embed
                </button>
              </div>
              <textarea
                aria-label={"Embed code for " + c.name}
                readOnly
                rows="4"
                value={embed}
                onFocus={(e) => e.target.select()}
              />
              <small role="status">
                {copied ||
                  (!site
                    ? "Embedding is limited to this local site. Public distribution is off."
                    : "Add this once. The category updates when the card reloads.")}
              </small>
            </>
          )}
          <small>
            Only confirmed partner credits count. Unpaid responses add zero. Leaving removes a
            member from the active count.
          </small>
        </div>
        <iframe
          title={"Preview for " + c.name}
          key={String(c.active)}
          src={"/partner-card/" + c.code}
          referrerPolicy="no-referrer"
        />
      </div>
      {c.receipts.length > 0 && (
        <details>
          <summary>Partner statement · {c.receipts.length} confirmed</summary>
          {c.receipts.map((p) => (
            <p key={p.reference}>
              {when(p.verifiedAt)} · {p.reference} · +{units(p.amount)} test CKB
            </p>
          ))}
          <button
            className="link"
            onClick={() =>
              save(
                "partner-statement.json",
                JSON.stringify(
                  {
                    name: c.name,
                    network: "devnet",
                    pooled: true,
                    unit: "shannons",
                    earned: c.earned,
                    receipts: c.receipts.map(({ reference, verifiedAt, amount }) => ({
                      reference,
                      verifiedAt,
                      amount,
                    })),
                  },
                  null,
                  2,
                ),
                "application/json",
              )
            }
          >
            <Download />
            Save statement
          </button>
        </details>
      )}
    </div>
  );
}

function MyPartners() {
  const [data, set] = useState(),
    [busy, wait] = useState(false),
    [name, edit] = useState(""),
    [error, fail] = useState("");
  useEffect(() => {
    let alive = true,
      timer;
    async function refresh() {
      try {
        const d = await api("studies/partners");
        if (alive) set(d);
      } catch (e) {
        if (alive) fail(e.message);
      }
      if (alive) timer = setTimeout(refresh, 3000);
    }
    if (!busy) refresh();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [busy]);
  async function update(path, body) {
    wait(true);
    fail("");
    try {
      set(await api("studies/partners/" + path, body));
      if (path === "create") edit("");
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <section className="placements">
      <h2>My placements</h2>
      <p>
        Give each community its own permanent signup card. A member’s first signup determines which
        partner gets credit for future partner tests. This browser manages your cards.
      </p>
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault();
          update("create", { name: name.trim() });
        }}
      >
        <label>
          Publication or community
          <input
            placeholder="e.g. Studio Journal"
            required
            maxLength={48}
            value={name}
            onChange={(e) => edit(e.target.value)}
          />
        </label>
        <button className="btn small" disabled={!name.trim() || busy || !data}>
          <Plus />
          Create placement
        </button>
      </form>
      {error && <div role="alert">{error}</div>}
      {data?.placements.map((c) => (
        <Placement
          card={c}
          key={c.code}
          base={data.embedOrigin}
          site={data.allowedSite}
          busy={busy}
          onSwitch={(c) => update("switch", { active: !c.active, code: c.code })}
        />
      ))}
      {data && !data.placements.length && (
        <div className="empty-placement">
          <Users />
          <div>
            <b>No placements yet</b>
            <small>Create your first card to preview it and start tracking signups.</small>
          </div>
        </div>
      )}
    </section>
  );
}

export function Partners({ status, manage }) {
  return (
    <article className="wrap inner narrow partners">
      <div className="partner-intro">
        <div>
          <span className="label">AdGlance Partners</span>
          <h1>
            Test ads with <em>your readers.</em>
          </h1>
          <p>
            Create one signup card for your publication. Readers choose their interests. Each
            completed paid response credits the publisher’s shared local node with 0.20 test CKB.
          </p>
          <div className="row">
            <a className="btn small" href={manage ? "#partners" : "#partners/manage"}>
              {manage ? "View split and receipts" : "My placements"} <ArrowRight />
            </a>
            <a className="link" href="#new/partners">
              Launch a partner test <ArrowUpRight />
            </a>
          </div>
        </div>
        <Allocation />
      </div>
      {manage ? <MyPartners /> : <LiveSplit status={status} />}
      <section className="partner-boundary">
        <b>How the pilot works</b>
        <p>
          Members consent to attribution when joining. A partner sees totals and its own credits.
          Answers stay with the business. Three readers have separate receivers. Publishers share a
          receiver and AdGlance has its own. The lab operates all seven nodes locally. Credits have
          no cash value or withdrawal option.
        </p>
      </section>
    </article>
  );
}
