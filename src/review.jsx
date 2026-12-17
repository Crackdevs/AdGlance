import { useState } from "react";
import { ArrowRight, RotateCcw } from "lucide-react";
import { allocation, units, stats } from "./core";

export function Amounts({ value, direct = false }) {
  return (
    <dl className="allocations">
      {[
        [direct ? "Host receiver" : "Participant", value.reader],
        ["Publisher", value.partner],
        ["AdGlance", value.platform],
        ["Total", value.total],
      ].map(([k, v]) => (
        <div key={k}>
          <dt>{k}</dt>
          <dd>{units(v)}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Grade({ value, pick, busy = false }) {
  return (
    <div className="grading">
      <span>Offer recall</span>
      <strong className="printonly">{value || "Unscored"}</strong>
      <div className="tabs" role="group" aria-label="Score offer recall">
        {["clear", "partial", "missed"].map((g) => (
          <button
            type="button"
            key={g}
            disabled={busy}
            aria-pressed={g === value}
            onClick={() => pick(g)}
          >
            {g[0].toUpperCase() + g.slice(1)}
          </button>
        ))}
      </div>
    </div>
  );
}

export function Evidence({ j, intended, who, grade, busy }) {
  return (
    <div className="evidence">
      <small>{who}</small>
      <blockquote>“{j.recall}”</blockquote>
      <p>
        Next step <b>{j.action}</b>{" "}
        <span className={j.action === intended ? "matched" : "different"}>
          {j.action === intended ? "Matched" : "Expected “" + intended + "”"}
        </span>
      </p>
      {j.confusion && <p>Unclear to this reader · {j.confusion}</p>}
      <Grade value={j.grade} pick={grade} busy={busy} />
    </div>
  );
}

export function Example() {
  const [declined, switchOutcome] = useState(false),
    [grade, pick] = useState("missed");
  const j = { state: "returned", recall: "A strawberry drink.", action: "Shop now", grade };
  const result = stats({ action: "Shop now", jobs: declined ? [] : [j] });
  return (
    <section className="example" aria-label="Sample campaign review">
      <div className="ex-bar">
        <div>
          <strong>Sample report</strong>
          <span>Pippa spring campaign</span>
        </div>
        <div className="tabs" role="group" aria-label="Compare response outcomes">
          {["Submitted", "Declined"].map((title, i) => (
            <button key={title} aria-pressed={declined === !!i} onClick={() => switchOutcome(!!i)}>
              {title}
            </button>
          ))}
        </div>
      </div>
      <div className="review-grid">
        <figure className="artwork">
          <div className="poster">
            <img src="./soda.png" alt="Pippa strawberry soda, 20% off your first box. Shop now." />
          </div>
          <figcaption>
            <small>Offer to remember</small>
            <b>20% off the first box</b>
            <span>Intended action · Shop now</span>
          </figcaption>
        </figure>
        <div className="decision">
          <div className="outcome">
            {declined ? (
              <div className="declined">
                <small>Invitation declined</small>
                <h3>No response to score</h3>
                <p>
                  The reader passed before submitting. Their place reopens for another eligible
                  reader.
                </p>
              </div>
            ) : (
              <Evidence
                who="Reader’s answer after 5 seconds"
                j={j}
                intended="Shop now"
                grade={pick}
              />
            )}
            <div role="status" className="reason">
              {declined
                ? "0 answers. The advertiser spends 1.00 test CKB less than for a submission."
                : result.hit
                  ? "1 answer. You marked the offer clear, so both the offer and next step count as recalled."
                  : grade === "partial"
                    ? "1 answer. Partial recall means the reader got some of the offer. Only Clear counts as a match."
                    : "1 answer. They remembered the drink and the button, but missed the discount. Try leading with 20% off."}
            </div>
          </div>
          <div className="cost">
            <div className="between">
              <b>Advertiser cost</b>
              <small>test CKB · Example only</small>
            </div>
            <Amounts value={allocation(true, result.n)} />
            <small>
              {declined ? "No submission means no reward." : "The score never changes the split."}{" "}
              No funds move here.
            </small>
          </div>
        </div>
      </div>
      <div className="example-foot">
        <a className="link" href="#partners/evidence">
          See Fiber payment evidence <ArrowRight />
        </a>
        <button
          className="link"
          onClick={() => {
            pick("missed");
            switchOutcome(false);
          }}
          hidden={!declined && grade === "missed"}
        >
          <RotateCcw />
          Reset example
        </button>
      </div>
    </section>
  );
}
