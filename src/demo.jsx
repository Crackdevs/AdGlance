import { useState } from "react";
import {
  ArrowRight,
  Play,
  Download,
  Check,
  ShieldCheck,
  Users,
  Inbox,
  Radio,
  ArrowDown,
} from "lucide-react";
import { api, save } from "./core";

const n = (x) => x.toLocaleString("en-US");
function Choice({ label, choices, value, set, busy }) {
  return (
    <fieldset disabled={busy} className="sizes">
      <legend>{label}</legend>
      <div>
        {choices.map((c) => (
          <button key={c} aria-pressed={c === value} onClick={() => set(c)}>
            {n(c)}
          </button>
        ))}
      </div>
    </fieldset>
  );
}
function Bench({ data }) {
  const { matching: m, verifier: v, mode } = data;
  const sum = (field) => m.campaigns.reduce((s, x) => s + x[field], 0);
  return (
    <div className="bench" aria-live="polite">
      <div className="between">
        <span className="label">Local run · {new Date(m.at).toLocaleTimeString()}</span>
        <button
          className="link"
          onClick={() =>
            save("adglance-demo.json", JSON.stringify(data, null, 2), "application/json")
          }
        >
          <Download />
          Save results
        </button>
      </div>
      <section className="test-section">
        <div className="bench-head">
          <span>01</span>
          <div>
            <h2>How the first person joins</h2>
            <p>
              A community adds one signup card to its site. AdGlance updates the topics on the card
              as campaigns need people. The business never has to find volunteers or post a link.
            </p>
          </div>
        </div>
        <div className="discovery">
          {[
            [
              Radio,
              "No members",
              m.topicsBefore.length +
                " openings listed by topic. Ads and screening details stay private.",
            ],
            [
              Users,
              "One signup",
              "A test profile joins through the community and selects Developer tools.",
            ],
            [
              Inbox,
              m.firstSignupInvites + " invitation",
              "Only the relevant campaign reaches the inbox. The test profile then leaves.",
            ],
          ].map(([Icon, title, text]) => (
            <div key={title}>
              <Icon />
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
          ))}
        </div>
        <small>
          The local check exercises the directory, consent and inbox. No external partner or live
          audience is connected.
        </small>
      </section>
      <section className="test-section">
        <div className="bench-head">
          <span>02</span>
          <div>
            <h2>{n(m.size)} profiles, three campaigns</h2>
            <p>
              Each campaign needs 25 responses. One in ten test profiles qualifies for each
              audience. Five people per campaign pass. Can the matching service refill their places?
            </p>
          </div>
        </div>
        <div className="bench-data">
          <div className="queues">
            {m.campaigns.map((c) => (
              <div key={c.topic}>
                <div className="between">
                  <b>{c.topic}</b>
                  <strong>
                    {c.pending} / {c.goal}
                  </strong>
                </div>
                <div className="slots" aria-hidden="true">
                  {Array.from({ length: c.goal }, (_, i) => (
                    <i
                      key={i}
                      className={
                        i < c.pending - c.replaced ? "base" : i < c.pending ? "refill" : ""
                      }
                    />
                  ))}
                </div>
                <small>
                  {n(c.eligible)} eligible · {c.initial} invited · {c.passed} passed · {c.replaced}{" "}
                  replaced
                </small>
              </div>
            ))}
            <div className="key">
              <span>Open invites</span>
              <span>Replacements</span>
              <span>Still needed</span>
            </div>
          </div>
          <aside>
            <span className="label">Invitation coverage</span>
            <strong>{sum("pending")} / 75</strong>
            <p>
              {sum("shortfall")
                ? sum("shortfall") + " places still need matches. All three topics stay listed."
                : "All 15 passes were replaced. No additional profiles are needed right now."}
            </p>
            <div className="between">
              <small>Initial match</small>
              <b>{m.matchingMs} ms</b>
            </div>
            <div className="between">
              <small>Refill</small>
              <b>{m.refillMs} ms</b>
            </div>
          </aside>
        </div>
        <small>
          Times cover one matching pass each, with test profiles already loaded. Invitations are
          separate from completed responses. This run collected zero answers.
        </small>
      </section>
      <section className="test-section">
        <div className="bench-head">
          <span>03</span>
          <div>
            <h2>Do the amounts add up?</h2>
            <p>
              Fiber handles individual rewards. A separate CKB script checks many records together.
              Each successful record must balance to exactly 1 test CKB. A decline must move zero.
            </p>
          </div>
        </div>
        <div className="vm-box">
          <div>
            <span className="vm-label">
              <ShieldCheck /> {mode === "executed" ? "Ran in CKB-VM" : "Saved CKB-VM run"}
            </span>
            <strong>{n(v.records)} records</strong>
            <p>One valid batch accepted</p>
            <small>
              {n(v.cycles)} VM cycles · {n(v.bytes)} bytes
            </small>
          </div>
          <div>
            <b>{v.rejected.length} invalid batches rejected</b>
            <div className="faults">
              {v.rejected.map((f) => (
                <span key={f.name}>
                  <Check />
                  {f.name}
                </span>
              ))}
            </div>
          </div>
        </div>
        <small>
          Synthetic records only. The script checks arithmetic, order and duplicate hashes within a
          batch. It cannot prove who was paid. No transaction was published.
        </small>
        <details>
          <summary>Inspect the batch</summary>
          <p>
            The records are ordered by payment hash. Changing even one byte breaks the commitment to
            that batch.
          </p>
          <b>CKB data hash</b>
          <code>{v.commitment}</code>
          <b>Verifier SHA-256</b>
          <code>{v.binary}</code>
          {mode === "recorded" && (
            <p>
              This computer used the included results. See contract/README.md to run the verifier
              locally.
            </p>
          )}
        </details>
      </section>
    </div>
  );
}
export function Demo({ status }) {
  const [size, setSize] = useState(10000),
    [batch, setBatch] = useState(500),
    [result, show] = useState(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  async function run() {
    wait(true);
    fail("");
    show(null);
    try {
      show(await api("demo", { size, batch }));
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <article className="wrap inner narrow lab">
      <span className="label">Interactive demo · Local only</span>
      <h1>
        What happens <em>at scale?</em>
      </h1>
      <p className="sub">
        Start with an empty panel, match three audiences and challenge a Nervos receipt script. Use
        test data without touching your campaigns or moving funds.
      </p>
      <div className="row" style={{ marginBottom: 22 }}>
        <a className="link" href="#rewards">
          See three Fiber payments <ArrowRight />
        </a>
      </div>
      <div className="lab-tools">
        <Choice
          label="Synthetic profiles"
          choices={[100, 1000, 10000]}
          set={(v) => {
            show(null);
            setSize(v);
          }}
          value={size}
          busy={busy}
        />
        <Choice
          label="Test records in one batch"
          choices={[25, 100, 500]}
          set={(v) => {
            show(null);
            setBatch(v);
          }}
          value={batch}
          busy={busy}
        />
        <button className="btn" disabled={busy} onClick={run}>
          <Play />
          {busy ? "Running…" : result ? "Run again" : "Run demo"}
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {!result && !busy && (
        <div className="bench-hint">
          <ArrowDown />
          Try 100 profiles first to see what happens when there aren’t enough matches.
        </div>
      )}
      {result && <Bench data={result} />}
      <div className="live-fiber">
        <div className="between">
          <h3>Live Fiber payments</h3>
          <span className="tag">
            {status.recipients
              ? "Recipient route ready"
              : status.ready
                ? "Operator nodes only"
                : "Devnet offline"}
          </span>
        </div>
        <p>
          AdGlance pays on completion, before the advertiser can score an answer. Separate receiver
          channels can process rewards in parallel. Only a confirmed Fiber payment and reconciled
          balances count as a reward.
        </p>
        <small>
          The matching check above moves no funds. The separate Fiber demo uses disposable test CKB
          with no cash value.
        </small>
        <div className="row">
          <a className="link" href="#fiber">
            How Nervos works <ArrowRight />
          </a>
          <a className="link" href="#operations">
            Live operations <ArrowRight />
          </a>
        </div>
      </div>
    </article>
  );
}
