import { useState, useRef, useLayoutEffect } from "react";
import { ArrowRight, Check, Minus, Download, RotateCcw } from "lucide-react";
import { Logo } from "./site";
import { save } from "./core";
import { terms, lines, compare, exportComparison } from "./compare-core";
const photo = "./headphones.webp";

function Creative({ id }) {
  const [title, subtitle] = lines(id);
  return (
    <div className="creative" data-version={id}>
      <div>
        <div className="sound">
          <i />
          <i />
          <i />
          <i />
          <i />
        </div>
        <b>{title}</b>
        <span>{subtitle}</span>
        <strong>Shop now</strong>
      </div>
      <img draggable="false" alt="Blue wireless headphones" src={photo} />
    </div>
  );
}

function Exposure({ id, finish }) {
  const [ready, show] = useState(false);
  useLayoutEffect(() => {
    let alive = true,
      raf,
      timer;
    function exit(phase) {
      if (!alive) return;
      alive = false;
      clearTimeout(timer);
      cancelAnimationFrame(raf);
      finish(phase);
    }
    const hidden = () => {
      if (document.hidden) exit("interrupted");
    };
    const blur = () => exit("interrupted");
    document.addEventListener("visibilitychange", hidden);
    window.addEventListener("blur", blur);
    const image = new Image();
    image.src = photo;
    Promise.all([
      image.decode(),
      document.fonts.load("720 48px Head"),
      document.fonts.load("600 20px Body"),
    ])
      .then(() => {
        if (!alive) return;
        if (document.hidden || !document.hasFocus()) return blur();
        show(true);
        raf = requestAnimationFrame(() => {
          if (document.hidden) return blur();
          timer = setTimeout(
            () => exit(document.hidden || !document.hasFocus() ? "interrupted" : "answer"),
            5000,
          );
        });
      })
      .catch(() => exit("error"));
    return () => {
      alive = false;
      cancelAnimationFrame(raf);
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", hidden);
      window.removeEventListener("blur", blur);
    };
  }, [id, finish]);
  return (
    <main className="exposure">
      {ready ? (
        <div>
          <Creative id={id} />
          <div className="countline" role="timer" aria-label="Five seconds">
            <div />
          </div>
        </div>
      ) : (
        <span role="status">Loading ad…</span>
      )}
    </main>
  );
}

function Recall({ second, lock }) {
  const [forgot, forget] = useState(false),
    [amount, write] = useState(""),
    [unit, choose] = useState(""),
    [term, pick] = useState("");
  const valid = forgot || (/^[0-9]{1,5}$/.test(amount) && unit);
  return (
    <form
      className="recall"
      autoComplete="off"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid && term)
          lock({ value: forgot ? null : Number(amount), unit: forgot ? "" : unit, term });
      }}
    >
      <h1 tabIndex="-1">What was the offer?</h1>
      <p>Answer from memory. It’s fine to skip a detail.</p>
      <fieldset disabled={forgot}>
        <legend>How much could you save?</legend>
        <div className="amount-choice">
          <input
            aria-label="Discount amount"
            inputMode="numeric"
            value={amount}
            maxLength={5}
            placeholder="Amount"
            onChange={(e) => {
              if (/^\d*$/.test(e.target.value)) write(e.target.value);
            }}
          />
          {["$", "%"].map((u) => (
            <button
              key={u}
              type="button"
              aria-label={u === "$" ? "Dollars" : "Percent"}
              aria-pressed={unit === u}
              onClick={() => choose(u)}
            >
              {u}
            </button>
          ))}
        </div>
      </fieldset>
      <label className="unsure">
        <input
          type="checkbox"
          checked={forgot}
          onChange={(e) => {
            forget(e.target.checked);
            choose("");
            write("");
          }}
        />{" "}
        I don’t remember the discount
      </label>
      <label className="eligibility">
        Which purchase qualified?
        <select value={term} onChange={(e) => pick(e.target.value)} required>
          <option value="" disabled>
            Choose an answer
          </option>
          {terms.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
      </label>
      <button className="btn" disabled={!valid || !term}>
        {second ? "Compare answers" : "Lock first answer"} <ArrowRight />
      </button>
    </form>
  );
}

function Results({ answers, pair, again }) {
  const { cards, best } = compare(answers);
  const title = best
    ? "Version " + best.id + " scored higher."
    : cards[0].score.total === 2
      ? "Full recall on both ads."
      : cards[0].score.total === 0
        ? "Both ads missed the mark."
        : "Both ads scored equally.";
  return (
    <article className="results wrap">
      <h1 tabIndex="-1">{title}</h1>
      <p>
        {pair ? "Two people saw one version each." : "You saw both versions."} One point for the
        correct discount and one for the order it applied to.
      </p>
      <div className="versions">
        {cards.map(({ id, position, score, discount, term }) => (
          <section key={id}>
            <div className="between">
              <h2>Version {id}</h2>
              <strong className={best?.id === id ? "ahead" : ""}>{score.total} / 2</strong>
            </div>
            <Creative id={id} />
            <small>
              {pair ? "Reader " + position : position === 1 ? "Shown first" : "Shown second"} ·{" "}
              {id === "A" ? "Benefit first" : "Discount first"}
            </small>
            <dl>
              {[
                ["Discount", discount, score.amount],
                ["Purchase", term, score.condition],
              ].map(([name, answer, ok]) => (
                <div key={name}>
                  <dt>{name}</dt>
                  <dd>
                    {answer}
                    <span
                      className={ok ? "correct" : "miss"}
                      role="img"
                      aria-label={ok ? "Correct" : "Missed"}
                    >
                      {ok ? <Check /> : <Minus />}
                    </span>
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
      <div className="interpret">
        <h3>What would you run?</h3>
        <p>
          {best
            ? "Version " + best.id + " is worth testing with more people."
            : cards[0].score.total === 2
              ? "Both versions communicated the full offer in this round."
              : cards[0].score.total === 0
                ? "Try putting the discount and the first-order condition together in a shorter headline."
                : "Check which detail was missed before revising the headline."}{" "}
          {pair
            ? "Recruit more viewers for each version before picking a campaign winner."
            : "The first ad may have helped you remember the second."}
          {!pair && " For a fairer test, show each new reader just one version."}
        </p>
      </div>
      <div className="row">
        <button className="btn" onClick={again}>
          <RotateCcw /> Reverse order & retry
        </button>
        <button
          className="link"
          onClick={() => save("AdGlance-comparison.csv", exportComparison(cards, pair))}
        >
          <Download /> Export CSV
        </button>
        <a href="#report" className="link">
          See a campaign report <ArrowRight />
        </a>
      </div>
    </article>
  );
}

export function Compare() {
  const [phase, set] = useState("ready"),
    [pair, two] = useState(false),
    [answers, record] = useState([]);
  const [order, reverse] = useState(() =>
    crypto.getRandomValues(new Uint8Array(1))[0] % 2 ? ["A", "B"] : ["B", "A"],
  );
  const stage = useRef(null),
    second = answers.length === 1;
  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    stage.current?.querySelector("h1")?.focus({ preventScroll: true });
  }, [phase]);
  function reset() {
    record([]);
    reverse([...order].reverse());
    set("ready");
  }
  function lock(a) {
    record([...answers, { ...a, id: order[answers.length] }]);
    set(second ? "result" : "next");
  }
  if (phase === "show") return <Exposure id={order[answers.length]} finish={set} />;
  return (
    <main className="duel" ref={stage}>
      <div className="wrap between duelbar">
        <Logo />
        <a href="#home" className="link">
          {phase === "result" ? "Back to home" : "Exit test"}
        </a>
      </div>
      {phase === "result" ? (
        <Results answers={answers} pair={pair} again={reset} />
      ) : (
        <section className="question wrap">
          <div className="round">
            {phase === "ready" ? "Ad comparison" : "Ad " + (second ? "2" : "1") + " of 2"}
          </div>
          {phase === "answer" ? (
            <Recall second={second} lock={lock} />
          ) : (
            <>
              {phase === "ready" ? (
                <>
                  <h1 tabIndex="-1">Five seconds per ad.</h1>
                  <p>
                    Look at each ad, then answer two questions from memory. Both ads and your
                    answers appear side by side at the end.
                  </p>
                  <fieldset className="people">
                    <legend>Who’s taking the test?</legend>
                    {[false, true].map((x) => (
                      <button
                        type="button"
                        key={String(x)}
                        aria-pressed={pair === x}
                        onClick={() => two(x)}
                      >
                        {x ? "Two people" : "Just me"}
                      </button>
                    ))}
                  </fieldset>
                  <small>
                    {pair
                      ? "Take turns on this device. Each person sees one ad."
                      : "You’ll see both ads, one at a time."}
                  </small>
                </>
              ) : phase === "next" ? (
                <>
                  <h1 tabIndex="-1">
                    {pair ? "Pass to the next person." : "Ready for the second ad?"}
                  </h1>
                  <p>
                    {pair
                      ? "Reader 2, look at the ad for five seconds. Then answer from memory without help from the first reader."
                      : "Your first answer is locked. You’ll have five seconds again, then you can compare your answers."}
                  </p>
                </>
              ) : (
                <>
                  <h1 tabIndex="-1">
                    {phase === "error" ? "The ad didn’t load." : "Viewing interrupted."}
                  </h1>
                  <p>
                    {phase === "error"
                      ? "Check your connection and try again."
                      : "Keep this tab in focus for the full five seconds. Replay this ad to continue."}
                  </p>
                </>
              )}
              <button className="btn" onClick={() => set("show")}>
                {second ? "Show second ad" : "Show first ad"} <ArrowRight />
              </button>
              {phase === "ready" && (
                <small className="privacy">Answers stay in this tab. No payments are made.</small>
              )}
            </>
          )}
        </section>
      )}
    </main>
  );
}
