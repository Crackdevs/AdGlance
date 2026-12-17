import { useEffect, useRef, useState } from "react";
import { ArrowRight, Check, EyeOff, Send, Clock } from "lucide-react";
import { api, actions, complete, closed } from "./core";
import { Logo } from "./site";

export function Player({ token, panel = false }) {
  const sample = !token;
  const [attempt, reset] = useState(0);
  const [seconds, remaining] = useState(5);
  const task = useRef(null);
  function restart() {
    show(null);
    fail("");
    write("");
    note("");
    select("");
    forget(false);
    set("ready");
    reset((n) => n + 1);
  }
  const [split, showSplit] = useState(false),
    [credited, showCredit] = useState(false);
  const [phase, set] = useState(sample ? "ready" : "loading"),
    [reward, paid] = useState(false);
  const [image, show] = useState(null),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const [recall, write] = useState(""),
    [action, select] = useState(""),
    [confusion, note] = useState("");
  const [blank, forget] = useState(false);
  const [personal, destination] = useState(false);
  const [replacement, changeInvoice] = useState("");
  const [station, allowNext] = useState(false);
  useEffect(() => {
    if (["ready", "action", "interrupted", "closed", "done", "retry"].includes(phase)) {
      task.current?.querySelector("h2")?.focus({ preventScroll: true });
      window.scrollTo(0, 0);
    }
  }, [phase, attempt]);
  function reflect(j) {
    showSplit(!!j.split);
    showCredit(!!j.participantPaid);
    allowNext(!!j.nextAllowed);
    destination(!!j.personal);
    paid(j.network === "devnet");
    if (j.retry) set("retry");
    else if (complete(j)) set("done");
    else if (closed(j)) set("closed");
    else if (j.state === "settling" || j.state === "checking" || j.state === "cancelling")
      set("pending");
    else if (j.stage === "answer") set("answer");
    else if (j.stage === "viewing") set("interrupted");
    else if (j.state === "held" || j.network === "local") set("ready");
    else set("pending");
  }
  useEffect(() => {
    if (sample || !["loading", "pending"].includes(phase)) return;
    let alive = true,
      timer;
    async function load() {
      try {
        const j = await api("play", null, token);
        if (alive) {
          fail("");
          reflect(j);
        }
      } catch (e) {
        if (alive) fail(e.message);
      }
      if (alive) timer = setTimeout(load, 2000);
    }
    load();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [phase]);
  async function start() {
    if (busy) return;
    wait(true);
    fail("");
    remaining(5);
    try {
      const src = sample
        ? "./bike.png"
        : "data:image/jpeg;base64," + (await api("play/start", {}, token)).image;
      const img = new Image();
      img.src = src;
      await img.decode();
      if (document.hidden) throw Error("Keep this tab visible for the full test.");
      show(src);
      set("viewing");
    } catch (e) {
      fail(e.message);
      set(sample ? "ready" : "interrupted");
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
        if (sample) {
          set("answer");
          return;
        }
        set("finishing");
        try {
          reflect(await api("play/finish", {}, token));
        } catch (e) {
          fail(e.message);
          set("loading");
        }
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
  async function submit(decline) {
    wait(true);
    fail("");
    try {
      if (busy) return;
      if (sample) return set("done");
      const data = decline
        ? {}
        : {
            recall: blank ? "I don’t remember" : recall.trim(),
            action,
            confusion: confusion.trim(),
          };
      reflect(await api("play/" + (decline ? "decline" : "submit"), data, token));
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  async function following() {
    wait(true);
    fail("");
    try {
      const next = await api("play/next", {}, token);
      location.replace("#take/" + next.invite);
    } catch (e) {
      fail(e.message);
      wait(false);
    }
  }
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
        {sample ? (
          <Logo />
        ) : (
          <strong className="logo">
            <img src="./mark.svg" alt="" />
            AdGlance
          </strong>
        )}
        <span className="tag">
          {sample
            ? "Practice · Nothing saved"
            : split
              ? "0.70 test CKB · demo"
              : reward
                ? "1 test CKB"
                : "Unpaid test"}
        </span>
      </div>
      <div className="box task" ref={task}>
        {phase === "ready" && (
          <>
            <span className="label">Five-second ad test</span>
            <h2 tabIndex={-1}>What will you remember?</h2>
            <p>
              Keep this tab visible for five seconds. When the ad disappears, describe the offer and
              choose the next step. Switching tabs interrupts the test.
            </p>
            <p>
              {sample
                ? "This practice ad is different from the sample report. Your answers stay on this page. No signup, payment or wallet."
                : "The test owner will see your answers. Leave out personal information. Forgetting is a useful result."}
            </p>
            {split ? (
              <p className="note">
                A completed answer triggers 0.70 test CKB for the participant node, 0.20 for the
                publisher and 0.10 for AdGlance. These local transfers have no cash value. Declining
                pays zero.
              </p>
            ) : personal ? (
              <p className="note">
                Your invoice was checked. Submission starts a 1 test CKB payment to your receiver.
                There is no platform fee or cash value. A decline sends nothing.
              </p>
            ) : (
              reward && (
                <p className="note">
                  The hold is ready. Submission releases 1 test CKB to the host’s second node. No
                  personal payout or cash value.
                </p>
              )
            )}
            <button className="btn" disabled={busy} onClick={start}>
              {busy ? "Preparing…" : "Show the ad"} <ArrowRight />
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
              Continue <ArrowRight />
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
            <button className="btn" disabled={!action || busy} onClick={() => submit(false)}>
              {sample ? "See my result" : "Submit response"} <Send />
            </button>
          </>
        )}
        {phase === "done" &&
          (sample ? (
            <>
              <span className="label">Your practice result</span>
              <h2 tabIndex={-1}>What came through?</h2>
              <div className="compare">
                <img src="./bike.png" alt="Bike rental ad" />
                <div>
                  <b>The offer</b>
                  <p>All-day bike rental for $12</p>
                  <b>You recalled</b>
                  <p>{blank ? "I don’t remember" : recall}</p>
                </div>
              </div>
              <p className="note">
                {action === "Book now"
                  ? "You picked the intended next step, Book now."
                  : "You chose “" + action + "”. The ad asked you to book now."}
              </p>
              <small>
                Only the selected action is matched automatically. A campaign owner scores the
                written answer. This practice costs nothing.
              </small>
              <a className="btn" href="#new">
                Test my ad <ArrowRight />
              </a>
            </>
          ) : (
            <>
              <span className="tile">
                <Check />
              </span>
              <h2 tabIndex={-1}>Thank you.</h2>
              <p>
                Your response is complete.{" "}
                {split
                  ? "Fiber confirmed 0.70 test CKB to the local participant node. The partner and platform shares also settled."
                  : personal
                    ? "Fiber confirmed 1 test CKB to your invoice."
                    : reward
                      ? "Both development nodes confirmed settlement."
                      : "This was an unpaid response."}{" "}
                {station
                  ? "Hand the screen back to the host."
                  : panel
                    ? ""
                    : "You can close this tab."}
              </p>
            </>
          ))}
        {phase === "retry" && (
          <>
            <h2 tabIndex={-1}>Replace your invoice</h2>
            <p>
              Your response is saved. The previous request expired or failed without a transfer.
              Supply a fresh invoice from the same receiver. Your answer stays private until
              settlement.
            </p>
            <label>
              New 1 test CKB devnet invoice
              <input
                value={replacement}
                autoComplete="off"
                maxLength={4096}
                onChange={(e) => changeInvoice(e.target.value.trim())}
              />
            </label>
            <button
              className="btn"
              disabled={busy || !replacement}
              onClick={async () => {
                wait(true);
                fail("");
                try {
                  reflect(await api("play/replace", { invoice: replacement }, token));
                } catch (e) {
                  fail(e.message);
                } finally {
                  wait(false);
                }
              }}
            >
              Retry reward
            </button>
          </>
        )}
        {phase === "closed" && (
          <>
            <h2 tabIndex={-1}>Test closed</h2>
            <p>This invitation is no longer active. You can close this tab.</p>
          </>
        )}
        {phase === "interrupted" &&
          (sample ? (
            <>
              <h2 tabIndex={-1}>Viewing interrupted</h2>
              <p>
                You left the tab before the five seconds ended. No response was recorded. Start over
                and keep this tab visible.
              </p>
            </>
          ) : (
            <>
              <EyeOff />
              <h2 tabIndex={-1}>Viewing interrupted</h2>
              <p>
                We can’t show this ad twice. Decline the test so the owner can invite someone new.
              </p>
            </>
          ))}
        {["loading", "finishing", "pending"].includes(phase) && (
          <>
            <Clock />
            <p>
              {phase === "pending"
                ? credited
                  ? "The participant node received 0.70 test CKB. Checking the remaining shares."
                  : "Checking payment status. Refreshing this page won’t send a second payment."
                : phase === "loading"
                  ? "Opening invitation…"
                  : "Preparing questions…"}
            </p>
          </>
        )}
        {station && (
          <button className="btn" disabled={busy} onClick={following}>
            Next participant <ArrowRight />
          </button>
        )}
        {error && <div role="alert">{error}</div>}
        {!sample && ["ready", "interrupted", "answer", "action"].includes(phase) && (
          <button className="link" disabled={busy} onClick={() => submit(true)}>
            Decline test
          </button>
        )}
        {panel && ["done", "closed", "loading", "pending", "retry"].includes(phase) && (
          <a className="link" href="#panel">
            Back to my tests <ArrowRight />
          </a>
        )}
        {sample && phase !== "ready" && (
          <button className="link" disabled={busy} onClick={restart}>
            Start over
          </button>
        )}
        {sample && (
          <a href="#home" className="link">
            Back to home
          </a>
        )}
      </div>
    </main>
  );
}
