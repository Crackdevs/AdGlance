import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { Example, Evidence, Amounts } from "./review";
import { Player } from "./player";
import { Logo } from "./site";
import { actions, units, save, stats, jpeg, pct, csv, settled, stamp } from "./core";
import proof from "./evidence.json";
import "./style.css";
import "./review.css";
import "./public.css";
import { Compare } from "./compare";
import { ArrowRight, Play } from "lucide-react";
import "./compare.css";
const practice = { src: "./bike.png", offer: "All-day bike rental for $12", action: "Book now" };
const paths = {
  compare: "Compare ads",
  example: "Response and reward",
  home: "Five-second ad tests",
  new: "Test my ad",
  sample: "Practice test",
  try: "Your test",
  report: "Campaign report",
  receipts: "Fiber receipts",
  guide: "Testing guide",
  pitch: "Project pitch",
  demo: "Product demo",
};
const initial = [
  "A strawberry drink.",
  "A new fruit soda in a pink can.",
  "I only remember the can.",
].map((recall, i) => ({
  recall,
  grade: "missed",
  action: "Shop now",
  state: "paid",
  network: "devnet",
  shares: proof.receipts.filter((r) => r.reader === i + 1),
}));
const Link = ({ to, children, kind = "link" }) => (
  <a className={kind} href={"#" + to}>
    {children}
  </a>
);
function Home() {
  return (
    <article className="wrap landing">
      <div>
        <h1>
          Which ad makes
          <br />
          the offer <em>clearer?</em>
        </h1>
        <p>
          Before you buy ad space, find out what people remember. Test two versions of the same ad
          for five seconds each.
        </p>
        <div className="row">
          <Link to="compare" kind="btn">
            Compare two ads <ArrowRight />
          </Link>
          <Link to="demo" kind="link watch">
            <Play /> Watch demo
          </Link>
        </div>
      </div>
      <figure>
        <img
          src="./headphones.webp"
          fetchPriority="high"
          alt="The blue headphones featured in both ads"
        />
      </figure>
    </article>
  );
}
function ReviewExample() {
  return (
    <article className="wrap overview inner">
      <h1>What does a response cost?</h1>
      <p className="sub">
        Switch between a submitted answer and a decline to see how rewards work.
      </p>
      <Example />
      <div className="row">
        <Link to="report">See the campaign report</Link>
        <Link to="sample">Try a single ad</Link>
      </div>
    </article>
  );
}
function Report() {
  const [rows, change] = useState(initial);
  const study = {
    title: "Pippa spring campaign",
    action: "Shop now",
    audience: "Scripted readers",
    offer: "20% off your first box",
    jobs: rows,
  };
  const { n, hit, action, both, feedback } = stats(study);
  return (
    <article className="wrap inner narrow study">
      <span className="label">Recorded campaign · Scripted answers</span>
      <h1>Pippa spring campaign</h1>
      <p className="sub">
        Try scoring a reply. Your changes only affect this view. The original campaign paid for
        complete answers, regardless of the score.
      </p>
      <div className="scores">
        {[
          ["Offer recalled", hit],
          ["Next step identified", action],
          ["Both understood", both],
        ].map(([k, v]) => (
          <div className="box" key={k}>
            <span>{k}</span>
            <strong>{pct(v, n)}</strong>
            <small>
              {v} of {n} readers
            </small>
          </div>
        ))}
      </div>
      <p className="note" role="status">
        {feedback} This example cannot predict sales.
      </p>
      <div className="row">
        <button className="link" onClick={() => change(initial)}>
          Reset scores
        </button>
        <button className="link" onClick={() => save("AdGlance-sample.csv", csv(study))}>
          Export CSV
        </button>
        <Link to="example">Compare a decline</Link>
        <Link to="receipts">Inspect recorded payments</Link>
      </div>
      <section className="answers">
        <h2>What people remembered</h2>
        <p>
          Use Clear for the full offer, Partial for some of it and Missed when the offer is absent.
        </p>
        <div className="review-grid real-review">
          <figure className="artwork">
            <div className="poster">
              <img src="./soda.png" alt="Pippa strawberry soda ad" />
            </div>
            <figcaption>
              <small>Offer to remember</small>
              <b>20% off the first box</b>
              <span>Intended action · Shop now</span>
            </figcaption>
          </figure>
          <div>
            {rows.map((j, i) => (
              <div className="reply" key={i}>
                <Evidence
                  who={"Reader " + (i + 1)}
                  intended="Shop now"
                  j={j}
                  grade={(grade) => change(rows.map((r, k) => (k === i ? { ...r, grade } : r)))}
                />
              </div>
            ))}
          </div>
        </div>
      </section>
      <Link to="new" kind="btn">
        Test my ad
      </Link>
    </article>
  );
}
function Receipts() {
  const [reader, pick] = useState(1);
  const rows = proof.receipts.filter((r) => r.reader === reader);
  const t = settled(initial);
  const verified =
    t.total === proof.total &&
    proof.total === 300000000 &&
    new Set(proof.receipts.map((r) => r.reference)).size === 9 &&
    proof.receipts.every(
      (r) =>
        r.status === "paid" &&
        r.paymentStatus === "Success" &&
        r.invoiceStatus === "Paid" &&
        r.fee === 0 &&
        r.senderBefore - r.senderAfter === r.amount &&
        r.receiverAfter - r.receiverBefore === r.amount,
    );
  return (
    <article className="wrap inner narrow">
      <span className="label">Recorded campaign · Nervos Fiber devnet</span>
      <h1>Follow the reward</h1>
      <p className="sub">
        One completed answer triggers three separate transfers. The advertiser sees the answer once
        all three settle. One other reader declined and moved zero.
      </p>
      <div className="receipt-summary">
        <b>Recorded transfers · test CKB</b>
        <Amounts value={t} />
        <small>
          {stamp(proof.completedAt)} · 3 readers · 9 invoices · {units(proof.fees)} in fees
        </small>
      </div>
      <div className="between">
        <div className="tabs">
          {[1, 2, 3].map((n) => (
            <button key={n} aria-pressed={reader === n} onClick={() => pick(n)}>
              Reader {n}
            </button>
          ))}
        </div>
        <a className="link" href="./AdGlance-Receipts.json" download>
          Save evidence
        </a>
      </div>
      <div className="records" aria-live="polite">
        {rows.map((r) => (
          <section key={r.reference}>
            <div>
              <h3>{r.role === "Partner" ? "Publisher" : r.role}</h3>
              <small>{r.reference}</small>
            </div>
            <div>
              <small>Sender balance</small>
              {units(r.senderBefore)} to {units(r.senderAfter)}
            </div>
            <div>
              <small>Receiver balance</small>
              {units(r.receiverBefore)} to {units(r.receiverAfter)}
            </div>
            <div>
              <small>{r.invoiceStatus}</small>
              <strong>+{units(r.amount)}</strong>
            </div>
          </section>
        ))}
      </div>
      <p className="note">
        {verified
          ? "All nine recorded debits and credits match."
          : "Receipt mismatch. Check the exported file."}{" "}
        Balances above are in test CKB. The local lab operated all seven nodes. These transfers have
        no cash value. This site reads a saved record and cannot move funds.
      </p>
      <details>
        <summary>How was each payment checked?</summary>
        <p>
          In the local run the sender returned Success, the invoice returned Paid and both channel
          balances changed by the stated amount. The control channel stayed unchanged. This page
          checks the arithmetic in the export. It has no direct connection to the nodes. Values in
          the file use 100,000,000 shannons per CKB.
        </p>
      </details>
      <div className="row">
        <Link to="report">Review answers</Link>
        <Link to="demo">Watch the payment flow</Link>
      </div>
    </article>
  );
}
function Create({ launch }) {
  const [src, set] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  async function upload(e) {
    const file = e.target.files[0];
    if (!file) return;
    e.target.value = "";
    set("");
    fail("");
    wait(true);
    try {
      set("data:image/jpeg;base64," + (await jpeg(file)));
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <article className="wrap inner narrow">
      <h1>Test my ad</h1>
      <p className="sub">
        Run a private practice test on this device. Choose an image, then let someone else take the
        test. No uploads, invitations or payments.
      </p>
      <form
        className="grid campaign-form"
        onSubmit={(e) => {
          e.preventDefault();
          let data = new FormData(e.target);
          const offer = data.get("offer").trim();
          if (!offer) return fail("Enter the main offer.");
          launch({ src, custom: true, offer, action: data.get("action") });
        }}
      >
        <label className="drop">
          {src ? <img src={src} alt="Selected ad" /> : <strong>Choose an image</strong>}
          <small>{busy ? "Preparing…" : "JPG, PNG or WebP · Up to 12 MB"}</small>
          <input
            aria-label="Ad image"
            type="file"
            disabled={busy}
            onChange={upload}
            accept="image/png,image/jpeg,image/webp"
          />
        </label>
        <div className="fields">
          <label>
            What should they remember?
            <textarea
              rows="3"
              name="offer"
              placeholder="The main benefit, price or offer"
              required
              maxLength={240}
            />
          </label>
          <label>
            Intended next step
            <select name="action" required defaultValue="">
              <option value="">Choose an action</option>
              {actions.slice(0, -1).map((a) => (
                <option key={a}>{a}</option>
              ))}
            </select>
          </label>
          {error && <p role="alert">{error}</p>}
          <button className="btn" disabled={busy || !src}>
            Prepare test
          </button>
          <Link to="sample">Use a practice ad instead</Link>
        </div>
      </form>
    </article>
  );
}
function Guide() {
  return (
    <article className="wrap inner narrow guide">
      <h1>Try AdGlance</h1>
      <p className="sub">
        Agencies can find out which parts of an ad people remember before buying traffic. The hosted
        version keeps practice answers in this tab. Refresh to reset.
      </p>
      <h2>Compare two ads</h2>
      <p>
        Choose <b>Just me</b> or take turns with another person on this device. The first version is
        chosen at random. Watch for five seconds, enter the discount and its unit, then select which
        purchase qualified. Lock the answer before showing the next ad. Each correct detail earns
        one point. Compare both versions and export the results. This exercise is separate from the
        recorded payments.
      </p>
      <div className="row">
        <Link kind="btn small" to="compare">
          Compare two ads
        </Link>
        <Link to="example">See how rewards work</Link>
      </div>
      <h2>Test a single ad</h2>
      <p>
        Choose <b>Show the ad</b> and keep the page visible for five seconds. Describe the offer
        from memory, choose <b>Continue</b>, pick an action and select <b>See my result</b>. Only
        the action is matched automatically.
      </p>
      <div className="row">
        <Link kind="btn small" to="sample">
          Try a 5-second test
        </Link>
        <Link to="new">Use your own image</Link>
      </div>
      <h2>Check the advertiser’s decision</h2>
      <p>
        All three scripted readers chose Shop now. Nobody mentioned the discount. Compare their
        answers with the brief, change a score, then export the CSV. The recorded rewards stay the
        same.
      </p>
      <div className="row">
        <Link to="report">Campaign report</Link>
        <Link to="receipts">Fiber receipts</Link>
      </div>
      <h2>What runs locally?</h2>
      <p>
        The demo video shows the advertiser launching a test with no matches, the publisher signup
        card, automatic invitations, one decline, three completed answers and nine real test
        payments. The local build needs a running development network. Publishing campaigns and
        sending payments are disabled here.
      </p>
      <p>
        The ad, reader profiles, responses and publisher are examples. The timer checks tab
        visibility and elapsed time. It cannot establish human attention or identity. Scale checks
        use synthetic profiles and records.
      </p>
      <h2>Where this could go</h2>
      <p>
        Recruit an opt-in panel through a food newsletter. Measure time to fill, useful answers and
        repeat agency orders. Repeat with local-language partners in another market once readers can
        control their own receivers. Public recruitment, paid plans and cash withdrawals are future
        work.
      </p>
      <div className="row">
        <Link to="pitch">Watch the pitch</Link>
        <Link to="demo">Watch the demo</Link>
      </div>
    </article>
  );
}
function Movie({ pitch }) {
  const media = useRef(null),
    [err, setError] = useState("");
  const file = "./AdGlance-" + (pitch ? "Pitch" : "Demo");
  const chapters = pitch
    ? [
        [0, "The problem"],
        [31.75, "Market size"],
        [51.8, "Pricing"],
        [70.3, "Unit economics"],
        [92.15, "Expansion"],
      ]
    : [
        [0, "Compare ads"],
        [56.75, "Campaign setup"],
        [79.7, "Find readers"],
        [111, "Fiber payments"],
        [117.4, "Check balances"],
        [144.95, "Report"],
      ];
  async function jump(seconds) {
    const movie = media.current;
    if (!movie) return;
    setError("");
    try {
      movie.currentTime = seconds;
      movie.scrollIntoView({ block: "center", behavior: "instant" });
      await movie.play();
    } catch (e) {
      if (e.name !== "AbortError")
        setError("Choose Play to continue, or download the video below.");
    }
  }
  return (
    <article className="wrap inner narrow film">
      <div className="between">
        <h1>{pitch ? "Project pitch" : "Product demo"}</h1>
        <Link to={pitch ? "demo" : "pitch"}>{pitch ? "Watch demo" : "Watch pitch"}</Link>
      </div>
      <video
        ref={media}
        aria-label={pitch ? "AdGlance project pitch" : "AdGlance product demo"}
        controls
        playsInline
        preload="metadata"
        poster={file + ".jpg?v=2"}
        src={file + ".mp4?v=2"}
      >
        <track label="English" kind="captions" srcLang="en" src={file + ".vtt?v=2"} />
      </video>
      <div className="chapters" role="group" aria-label="Jump to a chapter">
        {chapters.map(([time, label]) => (
          <button key={label} onClick={() => jump(time)}>
            <span>
              {Math.floor(time / 60)}:{String(Math.floor(time % 60)).padStart(2, "0")}
            </span>
            {label}
          </button>
        ))}
      </div>
      {err && <p role="alert">{err}</p>}
      <p>
        {pitch
          ? "How an agency could catch a missed offer before buying ad space, and what a test could earn. Pricing and order volumes are illustrative."
          : "The online comparison uses scripted answers in this video. The separate soda campaign shows nine recorded transfers on seven local Fiber nodes. Readers and publishers are scripted. Test CKB has no cash value."}{" "}
        Narrated with a synthetic voice.
      </p>
      {pitch && (
        <details>
          <summary>Market sources and assumptions</summary>
          <p>
            <a
              className="link"
              href="https://www.iab.com/insights/internet-advertising-revenue-report-full-year-2025/"
              rel="noreferrer"
              target="_blank"
            >
              IAB and PwC
            </a>{" "}
            reported $294.6 billion in U.S. internet advertising revenue for 2025. This figure
            describes the wider advertising industry. AdGlance sells tests to a smaller group.
          </p>
          <p>
            The{" "}
            <a
              className="link"
              href="https://www.census.gov/data/datasets/2023/econ/cbp/2023-cbp.html"
              rel="noreferrer"
              target="_blank"
            >
              2023 U.S. Census data
            </a>{" "}
            count 15,512 advertising agency establishments with employees. Under NAICS 541810, 1,859
            had 5–9 employees, 1,300 had 10–19 and 1,000 had 20–49. These 4,159 locations are a
            potential audience. One firm may operate several locations.
          </p>
          <p>
            At $39 for 25 responses, 100 buyers ordering 48 times a year would generate $187,200 in
            orders. The proposed 10% share leaves $18,720 before operating expenses. If every target
            location bought at that rate, annual order volume would be $7,785,648. Actual demand and
            savings have yet to be measured.
          </p>
        </details>
      )}
      <div className="row">
        <a className="link" href={file + ".mp4?v=2"} download>
          Download video
        </a>
        <Link to="compare">Compare two ads</Link>
        <Link to="guide">Testing instructions</Link>
        <Link to="receipts">Inspect receipts</Link>
      </div>
    </article>
  );
}
function App() {
  const [route, go] = useState(location.hash),
    [menu, toggle] = useState(false),
    [brief, set] = useState(null);
  const hash = route.slice(1),
    page = hash === "partners/evidence" ? "receipts" : Object.hasOwn(paths, hash) ? hash : "home";
  const nav = useRef(null);
  useEffect(() => {
    let change = () => {
      go(location.hash);
      toggle(false);
      if (location.hash !== "#try") set(null);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    document.title = paths[page] + " · AdGlance";
    window.scrollTo(0, 0);
    document.querySelector("main[tabindex]")?.focus({ preventScroll: true });
  }, [route]);
  if (page === "compare") return <Compare />;
  if (page === "sample" || (page === "try" && brief))
    return <Player key={route} brief={page === "sample" ? practice : brief} />;
  return (
    <>
      <header
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            toggle(false);
            nav.current.focus();
          }
        }}
        onClick={(e) => {
          if (e.target.closest("a")) toggle(false);
        }}
      >
        <div className="wrap bar">
          <Logo />
          <div className="row">
            <button
              ref={nav}
              className="hamburger"
              aria-expanded={menu}
              aria-label="Toggle menu"
              onClick={() => toggle(!menu)}
            >
              {menu ? "Close" : "Menu"}
            </button>
          </div>
          <nav className={menu ? "open" : ""}>
            {[
              page === "home" ? ["sample", "Single ad test"] : ["compare", "Compare ads"],
              ["report", "Campaign report"],
              ["receipts", "Fiber receipts"],
              ["pitch", "Videos"],
              ["guide", "Guide"],
            ].map(([to, label]) => (
              <a
                key={to}
                href={"#" + to}
                aria-current={
                  page === to || (page === "demo" && to === "pitch") ? "page" : undefined
                }
              >
                {label}
              </a>
            ))}
          </nav>
          <Link to="new" kind="btn quiet small">
            Test my ad
          </Link>
        </div>
      </header>
      <main tabIndex={-1}>
        {page === "home" ? (
          <Home />
        ) : page === "example" ? (
          <ReviewExample />
        ) : page === "report" ? (
          <Report />
        ) : page === "receipts" ? (
          <Receipts />
        ) : page === "guide" ? (
          <Guide />
        ) : page === "pitch" || page === "demo" ? (
          <Movie key={page} pitch={page === "pitch"} />
        ) : (
          <Create
            launch={(b) => {
              set(b);
              location.hash = "try";
            }}
          />
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
