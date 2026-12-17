import { useEffect, useState } from "react";
import { ArrowRight, Check, Download, Layers, Play, ShieldCheck, Radio } from "lucide-react";
import { api, save, jpeg, stamp, units } from "./core";

const duration = (x) => (x < 1000 ? Math.round(x) + " ms" : (x / 1000).toFixed(2) + " s");

export function Rewards({ status }) {
  const [connection, offline] = useState("");
  const [state, set] = useState(null),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  useEffect(() => {
    if (!status.lab) return;
    let live = true,
      timer;
    async function read() {
      try {
        const r = await api("receiver-lab");
        if (live) {
          set(r);
          offline("");
        }
      } catch (e) {
        if (live) offline(e.message);
      }
      if (live) timer = setTimeout(read, 700);
    }
    if (!busy) read();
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
      set(await api("receiver-lab", { testCkbEach: 1, receivers: 3, image }));
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  const r = state?.last,
    working = busy || state?.running,
    ready = status.lab && status.ready && status.routes === 3;
  return (
    <article className="wrap narrow inner rewards">
      <div className="between">
        <span className="label">Nervos Fiber · Local devnet</span>
        <span className={"tag " + (ready ? "ok" : "")}>
          <Radio />
          {ready
            ? "3 receiver routes ready"
            : status.ready
              ? "Operator channel ready"
              : "Devnet offline"}
        </span>
      </div>
      <h1>
        Three answers. <em>Three rewards.</em>
      </h1>
      <p className="sub">
        Follow three payments from a single advertiser to three separate Fiber nodes. Each complete
        answer sends 1.00 test CKB to a local participant receiver. No publisher share or platform
        fee.
      </p>
      <section className="reward-action">
        <div>
          <h3>
            {state?.failed
              ? "Run paused for review"
              : working
                ? state?.stage || "Preparing local invoices"
                : "Start a new devnet run"}
          </h3>
          <p>
            Three scripted profiles use separate invoices. The app also checks a decline and repeats
            each submission. All nodes run locally. Test CKB has no cash value.
          </p>
        </div>
        {status.lab ? (
          <button
            className="btn"
            disabled={!!connection || !ready || !state || working || state.failed}
            onClick={run}
          >
            <Play />
            {working ? "Checking…" : "Send 3 test CKB"}
          </button>
        ) : (
          <a className="btn quiet" href="#fiber">
            Payment setup <ArrowRight />
          </a>
        )}
      </section>
      {(connection || error) && <div role="alert">{connection || error}</div>}
      {state?.failed && (
        <p role="alert">
          A check did not finish. Further runs are locked until the original invoices and channels
          have been reconciled.
        </p>
      )}
      {!status.lab && (
        <div className="note">
          Start the seven-node launcher to run the live check. The matching demo and offline receipt
          verifier are separate.
        </div>
      )}
      {r && (
        <section className="reward-log">
          <div className="between">
            <h3>Recorded run · Fiber devnet</h3>
            <button
              className="link"
              onClick={() =>
                save("adglance-fiber.json", JSON.stringify(r, null, 2), "application/json")
              }
            >
              <Download />
              Save evidence
            </button>
          </div>
          <small>
            {stamp(r.completedAt)} · FNN {r.version} · Devnet block {r.height} at start
          </small>
          <div className="reward-stats">
            <div>
              <small>Receivers paid</small>
              <strong>{r.receipts.length} / 3</strong>
            </div>
            <div>
              <small>Total transferred</small>
              <strong>
                {r.totalTestCKB} <span>test CKB</span>
              </strong>
            </div>
            <div>
              <small>Channel fees</small>
              <strong>
                {r.fees} <span>test CKB</span>
              </strong>
            </div>
            <div>
              <small>Send to verification</small>
              <strong>{duration(r.sendToVerificationMs)}</strong>
            </div>
          </div>
          <div className="ledger">
            <div className="ledger-head">
              <span>Participant</span>
              <span>Sender balance</span>
              <span>Receiver balance</span>
              <span>Invoice</span>
            </div>
            {r.receipts.map((row) => (
              <div key={row.reference} className="ledger-row">
                <div>
                  <b>Receiver {row.receiver}</b>
                  <small>{row.reference}</small>
                </div>
                <div>
                  <small>Sender</small>
                  {units(row.senderBefore)} <ArrowRight /> {units(row.senderAfter)}
                </div>
                <div>
                  <small>Receiver</small>
                  {units(row.receiverBefore)} <ArrowRight /> {units(row.receiverAfter)}
                </div>
                <b>
                  <Check />
                  {row.invoiceStatus} · +{units(row.amount)}
                </b>
              </div>
            ))}
          </div>
          <small>
            Balances in test CKB per channel. Each row pairs the sender’s payment status with the
            receiving node’s invoice and both nodes’ balances.
          </small>
          <div className="reward-proof">
            <div>
              <Layers />
              <b>{r.overlappingSendRequests ? "Three overlapping requests" : "One dispatch"}</b>
              <p>
                {r.overlappingSendRequests
                  ? "All three payment requests were in flight together. "
                  : "The app dispatched payments together. "}
                The time shown covers this run from the first send through balance checks. It
                excludes the ad timer.
              </p>
            </div>
            <div>
              <ShieldCheck />
              <b>No duplicate rewards</b>
              <p>
                Resubmitting all three answers moved {r.replayTestCKB} test CKB. A separate decline
                moved {r.declineTestCKB}. The control channel stayed unchanged.
              </p>
            </div>
          </div>
        </section>
      )}
      <div className="row">
        <a className="link" href="#fiber">
          How Fiber works <ArrowRight />
        </a>
        <a className="link" href="#demo">
          Compare with matching <ArrowRight />
        </a>
      </div>
    </article>
  );
}
