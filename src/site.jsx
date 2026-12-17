import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  Plus,
  X,
  Menu,
  Layers,
  ChevronDown,
  CircleDollarSign,
  HandCoins,
} from "lucide-react";
import { plan } from "./core";
import { Example } from "./review";

export const Logo = () => (
  <a href="#home" className="logo" aria-label="AdGlance home">
    <img src="./mark.svg" alt="" />
    AdGlance
  </a>
);

export function Header({ page, guest = false }) {
  const [menu, toggle] = useState("");
  const header = useRef(),
    hamburger = useRef(),
    more = useRef();
  useEffect(() => {
    function close(e) {
      if (e.type === "keydown") {
        if (e.key !== "Escape" || !menu) return;
        (menu === "mobile" ? hamburger : more).current?.focus();
      } else if (header.current?.contains(e.target)) return;
      toggle("");
    }
    document.addEventListener("pointerdown", close);
    document.addEventListener("focusin", close);
    document.addEventListener("keydown", close);
    return () => {
      for (const event of ["pointerdown", "focusin", "keydown"])
        document.removeEventListener(event, close);
    };
  }, [menu]);
  useEffect(() => {
    if (menu === "mobile") header.current?.querySelector("nav a")?.focus();
  }, [menu]);
  if (guest)
    return (
      <header>
        <div className="wrap bar">
          <Logo />
          <span className="tag">Participant</span>
        </div>
      </header>
    );
  const item = ([path, title]) => (
    <a key={path} href={"#" + path} aria-current={page === path ? "page" : undefined}>
      {title}
    </a>
  );
  return (
    <header
      ref={header}
      onClick={(e) => {
        if (e.target.closest("a")) toggle("");
      }}
    >
      <div className="wrap bar">
        <Logo />
        <nav id="navigation" aria-label="Main" className={menu === "mobile" ? "open" : ""}>
          {[
            ["tests", "My tests"],
            ["operations", "Operations"],
            ["partners", "Partners"],
            ["panel", "Take tests"],
          ].map(item)}
          <div className="more-nav">
            <button
              ref={more}
              aria-expanded={menu === "more"}
              aria-controls="resources"
              onClick={() => toggle(menu === "more" ? "" : "more")}
            >
              More <ChevronDown />
            </button>
            <div id="resources" hidden={!menu}>
              {[
                ["pricing", "Pricing"],
                ["fiber", "Why Nervos"],
                ["demo", "Scale demo"],
              ].map(item)}
            </div>
          </div>
        </nav>
        <div className="row">
          {page !== "new" && (
            <a href="#new" className={"btn small" + (page === "home" ? " quiet" : "")}>
              <Plus />
              New campaign
            </a>
          )}
          <button
            ref={hamburger}
            className="hamburger"
            aria-controls="navigation"
            aria-expanded={menu === "mobile"}
            aria-label="Toggle menu"
            onClick={() => toggle(menu === "mobile" ? "" : "mobile")}
          >
            {menu === "mobile" ? <X /> : <Menu />}
          </button>
        </div>
      </div>
    </header>
  );
}
export function Home() {
  return (
    <article className="wrap overview">
      <div className="introduction">
        <div>
          <h1>
            See what shoppers <em>remember.</em>
          </h1>
          <p>
            Run a five-second ad test before buying traffic. See if shoppers recall your offer and
            know what to do next.
          </p>
        </div>
        <div className="entry">
          <a href="#sample" className="btn">
            Try a 5-second test <ArrowRight />
          </a>
          <small>No signup or wallet required</small>
        </div>
      </div>
      <Example />
      <section className="next-step" id="how">
        <h2>Test your own ad</h2>
        <div>
          <p>
            Upload an image and choose who should see it. AdGlance invites matching panel members
            and replaces anyone who declines. Your campaign waits if nobody qualifies.
          </p>
          <div className="row">
            <a href="#new" className="link">
              Launch a campaign <ArrowRight />
            </a>
            <a className="link" href="#new/partners">
              Use a publisher’s audience <ArrowRight />
            </a>
          </div>
        </div>
      </section>
    </article>
  );
}
export function Pricing() {
  const [price, set] = useState(39),
    [cost, change] = useState(0.28),
    [fixed, overhead] = useState(1000);
  const { payout, variable, contribution, breakEven } = plan(price, cost, fixed);
  const usd = (x) => x.toLocaleString("en-US", { style: "currency", currency: "USD" });
  return (
    <article className="wrap narrow inner">
      <h1>
        Pay for <em>answers.</em>
      </h1>
      <p className="sub">
        Test with your local panel today. Paid recruitment is a proposed service. All prices below
        are in US dollars.
      </p>
      <div className="plans">
        <div className="box">
          <span className="label">Available locally</span>
          <h3>Local matching</h3>
          <h2>$0</h2>
          <p>
            Automatically invite enrolled volunteers, score their responses and export a report for
            a client.
          </p>
          <a className="btn" href="#new">
            Start free <ArrowRight />
          </a>
        </div>
        <div className="box pale">
          <span className="label">Proposed pilot</span>
          <h3>Recruit for me</h3>
          <h2>
            $39 <small>/ 25 responses</small>
          </h2>
          <p>
            One ad tested with 25 people in a chosen customer group. Includes participant rewards
            and a client report.
          </p>
          <b>Proposed only. No checkout or cash payments.</b>
        </div>
      </div>
      <div className="split">
        <h2>Can it pay for itself?</h2>
        <div>
          <p>
            Adjust the assumptions for a 25-person test. The proposal pays each person $0.70 and
            allows $3.50 per test for processing and support. Recruitment includes screening and
            replacements.
          </p>
          {[
            [price, set, 15, 80, 1, "Price per test"],
            [cost, change, 0, 1.5, 0.02, "Recruitment per person"],
            [fixed, overhead, 0, 5000, 100, "Monthly fixed costs"],
          ].map(([value, fn, min, max, step, label]) => (
            <label className="slider" key={label}>
              <span className="between">
                {label} <b>{usd(value)}</b>
              </span>
              <input
                type="range"
                aria-label={label}
                {...{ min, max, value, step }}
                onChange={(e) => fn(+e.target.value)}
              />
            </label>
          ))}
          <div className="note calc">
            <div>
              Rewards per test <b>{usd(payout)}</b>
            </div>
            <div>
              Total variable cost <b>{usd(variable)}</b>
            </div>
            <div>
              Left per test <b>{usd(contribution)}</b>
            </div>
            <strong>
              {breakEven == null
                ? "Each test needs a higher price or lower cost."
                : breakEven + " tests a month to cover fixed costs"}
            </strong>
          </div>
          <p>
            Illustrative costs only. Profitability depends on repeat orders and the real costs of
            finding customers, recruiting participants and running the service. Test CKB has no cash
            value.
          </p>
        </div>
      </div>
    </article>
  );
}
export function Fiber({ status }) {
  const live = status.ready && status.network === "devnet";
  return (
    <article className="wrap narrow inner">
      <h1>
        How rewards <em>work.</em>
      </h1>
      <p className="sub">
        If a shopper forgets the offer, the advertiser still learns something. Standard paid
        campaigns reward a complete answer with 1 test CKB. In a partner test the same budget pays
        0.70 to the participant, 0.20 to the publisher and 0.10 to AdGlance on the local devnet.
        Scoring never affects rewards.
      </p>
      <div className="row" style={{ marginBottom: 25 }}>
        <a className="btn small quiet" href="#partners">
          Partner split <ArrowRight />
        </a>
        <a className="btn small" href="#rewards">
          Three-receiver demo <ArrowRight />
        </a>
      </div>
      <div className="box pale">
        <div className="between">
          <h3>Payment rules</h3>
          <span className={"tag " + (live ? "ok" : "")}>
            {status.recipients ? "Recipient route ready" : "Participant rewards offline"}
          </span>
        </div>
        <div className="steps">
          {[
            [
              CircleDollarSign,
              "Reserve",
              "Check the invoice, direct channel and capacity. Reserve one place in the app. No payment is sent yet.",
            ],
            [
              HandCoins,
              "Release",
              "Send 1 test CKB on submission, before scoring. A decline or timeout releases the place without a transfer.",
            ],
            [
              Layers,
              "Verify",
              "Check the payment status and both sides of the sending channel. An uncertain result stays pending.",
            ],
          ].map(([I, t, d]) => (
            <div key={t}>
              <I />
              <h3>{t}</h3>
              <p>{d}</p>
            </div>
          ))}
        </div>
      </div>
      <div className="split">
        <h2>Why Nervos?</h2>
        <div>
          <p>
            One test can require dozens of small rewards. A payment channel on Nervos CKB lets Fiber
            update the balances off-chain for each response. The ad and answers stay on this
            computer.
          </p>
          <p>
            Open a funded test to inspect its receipts. A separate local CKB script can check the
            arithmetic. It can’t prove a payment happened or determine if someone answered honestly.
          </p>
          <p>
            Standard automatic campaigns require a separate participant receiver on the same devnet.
            Partner tests use three local reader nodes. Direct invitations use the original two
            operator nodes for a local demonstration. Test CKB has no cash value.
          </p>
          {!status.recipients && (
            <p className="note">
              Paid campaigns wait for a receiver channel. Unpaid pilots can run now. Check the local
              Fiber connection before starting a paid test.
            </p>
          )}
          <a className="link" href="#tests">
            View my tests <ArrowRight />
          </a>
          <p>
            <a className="link" href="#demo">
              Check a batch in CKB-VM <ArrowRight />
            </a>
          </p>
        </div>
      </div>
    </article>
  );
}
