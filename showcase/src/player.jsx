import { useState, useRef, useEffect } from "react";
import { actions } from "./core";
import { Logo } from "./site";
import { Grade } from "./review";
import { ArrowRight, Send } from "lucide-react";
export function Player({ brief }) {
  const sample = true;
  const [phase, set] = useState("ready"),
    [score, grade] = useState(null);
  const [seconds, remaining] = useState(5),
    [attempt, reset] = useState(0);
  const task = useRef(null);
  const [image, show] = useState(null),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const [recall, write] = useState(""),
    [action, select] = useState(""),
    [confusion, note] = useState("");
  const [blank, forget] = useState(false);

  function restart() {
    show(null);
    grade(null);
    write("");
    note("");
    select("");
    forget(false);
    set("ready");
    reset((n) => n + 1);
  }
  useEffect(() => {
    task.current?.querySelector("h2")?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [attempt, phase]);
  async function start() {
    wait(true);
    fail("");
    remaining(5);
    try {
      const img = new Image();
      img.src = brief.src;
      await img.decode();
      if (document.hidden) {
        set("interrupted");
        return;
      }
      show(brief.src);
      set("viewing");
    } catch {
      fail("The image did not load. Please try again.");
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    if (phase !== "viewing") return;
    let timer,
      frame,
      ticks,
      active = true;
    function interrupt() {
      if (!document.hidden || !active) return;
      active = false;
      clearInterval(ticks);
      cancelAnimationFrame(frame);
      clearTimeout(timer);
      show(null);
      set("interrupted");
    }
    frame = requestAnimationFrame(() => {
      if (document.hidden) return interrupt();
      const start = performance.now();
      ticks = setInterval(
        () => remaining(Math.max(1, Math.ceil(5 - (performance.now() - start) / 1000))),
        100,
      );
      timer = setTimeout(async () => {
        if (document.hidden) return interrupt();
        if (!active) return;
        active = false;
        clearInterval(ticks);
        show(null);
        set("answer");
      }, 5000);
    });
    document.addEventListener("visibilitychange", interrupt);
    return () => {
      active = false;
      clearInterval(ticks);
      cancelAnimationFrame(frame);
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", interrupt);
    };
  }, [phase]);

  if (phase === "viewing")
    return (
      <main className="viewer">
        <img src={image} alt="Ad shown for five seconds" />
        <span className="time-left" role="timer">
          {seconds} s
        </span>
        <div className="ticker" />
      </main>
    );
  return (
    <main className="participate">
      <div className="between">
        <Logo />
        <span className="tag">Practice · No payments</span>
      </div>
      <div className="box task" ref={task}>
        {phase === "ready" && (
          <>
            <span className="label">Five-second ad test</span>
            <h2 tabIndex={-1}>What will you remember?</h2>
            <p>
              Keep this tab visible. Once the ad disappears, describe the offer and choose the next
              step. Switching tabs interrupts the test.
            </p>
            <p>
              {brief.custom
                ? "Hand the device to someone who hasn’t seen your ad."
                : "We’ll use a different ad from the sample report."}{" "}
              The image and your answer stay in this tab.
            </p>
            <button className="btn" disabled={busy} onClick={start}>
              {busy ? "Preparing…" : "Show the ad"}
            </button>
          </>
        )}
        {phase === "answer" && (
          <>
            <span className="label">Your first impression</span>
            <h2 tabIndex={-1}>What do you remember?</h2>
            <label>
              What was being offered?
              <textarea
                autoFocus
                rows="3"
                placeholder="In your own words, what stood out?"
                maxLength={450}
                value={recall}
                disabled={blank}
                onChange={(e) => write(e.target.value)}
              />
            </label>
            <label className="tick">
              <input type="checkbox" checked={blank} onChange={(e) => forget(e.target.checked)} />I
              don’t remember the offer
            </label>
            <button
              className="btn"
              disabled={!blank && recall.trim().length < 3}
              onClick={() => set("action")}
            >
              Continue{" "}
            </button>
          </>
        )}
        {phase === "action" && (
          <>
            <h2 tabIndex={-1}>What was the next step?</h2>
            <p>Choose what the ad asked you to do.</p>
            <div className="options">
              {actions.map((x) => (
                <button key={x} aria-pressed={action === x} onClick={() => select(x)}>
                  {x}
                </button>
              ))}
            </div>
            <label>
              Anything confusing? (optional)
              <textarea
                rows="2"
                value={confusion}
                maxLength={240}
                onChange={(e) => note(e.target.value)}
              />
            </label>
            <button className="link" disabled={busy} onClick={() => set("answer")}>
              Edit my answer
            </button>
            <button className="btn" disabled={!action || busy} onClick={() => set("done")}>
              {sample ? "See my result" : "Submit response"} <Send />
            </button>
          </>
        )}

        {phase === "done" && (
          <>
            <span className="label">Your practice result</span>
            <h2 tabIndex={-1}>What came through?</h2>
            <div className="compare">
              <img src={brief.src} alt="The ad under review" />
              <div>
                <b>The offer</b>
                <p>{brief.offer}</p>
                <b>You recalled</b>
                <p>{blank ? "I don’t remember" : recall}</p>
              </div>
            </div>
            <p className="note">
              {action === brief.action
                ? "You picked the intended next step, " + action + "."
                : "You picked “" + action + "”. The ad asked for “" + brief.action + "”."}
            </p>
            <small>
              How much of the offer came through? Score the wording yourself. Only the next step is
              matched automatically.
            </small>
            <Grade value={score} pick={grade} />
            {score && (
              <p role="status">
                {score === "clear"
                  ? "The offer came through. Try another reader."
                  : score === "partial"
                    ? "The reader got some of it. Make the key detail more prominent."
                    : "Try leading with the main benefit and retest."}
              </p>
            )}
            <a className="btn" href="#report">
              See the campaign report
            </a>
            <a className="link" href="#new">
              Test my ad
            </a>
          </>
        )}
        {phase === "interrupted" && (
          <>
            <h2 tabIndex={-1}>Viewing interrupted</h2>
            <p>Start again and keep this tab visible for the full five seconds.</p>
          </>
        )}
        {error && <p role="alert">{error}</p>}
        {phase !== "ready" && (
          <button className="link" onClick={restart}>
            Start over
          </button>
        )}
        <a className="link" href="#home">
          Back to home
        </a>
      </div>
    </main>
  );
}
