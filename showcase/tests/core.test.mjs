import test from "node:test";
import assert from "node:assert/strict";
import { stats, pct, plan, csv, allocation, units, settled, ONE } from "../src/core.js";
const good = {
  recall: '=SUM("x")',
  action: "Book now",
  grade: "clear",
  state: "returned",
  network: "local",
};
const sample = {
  title: "A,B",
  offer: "20% off",
  action: "Book now",
  jobs: [
    good,
    { ...good, grade: null, action: "Shop now", state: "paid" },
    { ...good, state: "held" },
    { ...good, state: "cancelled" },
  ],
};
test("Exclude unresolved and declined attempts", () => assert.equal(stats(sample).n, 2));
test("Unscored replies remain separate", () => {
  const s = stats(sample);
  assert.equal(s.graded, 1);
  assert.equal(s.action, 1);
  assert.equal(s.both, 1);
  assert.match(s.feedback, /Score/);
});
test("No empty percentage", () => {
  assert.equal(pct(0, 0), "—");
  assert.equal(pct(1, 3), "33%");
});
test("Feedback responds to misses", () =>
  assert.match(
    stats({ ...sample, jobs: [{ ...good, grade: "partial" }] }).feedback,
    /offer more prominent/,
  ));
test("CSV contains only answers, quotes cells and neutralizes formulas", () => {
  const out = csv(sample);
  assert.ok(out.includes("'=SUM("));
  assert.ok(out.includes('"A,B"'));
  assert.equal(out.split("\r\n").length, 4);
});
test("Economics include all variable costs", () => {
  assert.deepEqual(plan(39, 0.28, 1000), {
    payout: 17.5,
    variable: 28,
    contribution: 11,
    breakEven: 91,
  });
  assert.equal(plan(28, 0.28, 1000).breakEven, null);
});

test("A miss still counts, a decline earns zero, and the score never changes cost", () => {
  for (const grade of ["missed", "partial", "clear"]) {
    const result = stats({ ...sample, jobs: [{ ...good, grade }, { state: "cancelled" }] });
    assert.equal(result.hit, grade === "clear" ? 1 : 0);
    assert.deepEqual(allocation(true, result.n), {
      reader: 70000000,
      partner: 20000000,
      platform: 10000000,
      total: ONE,
    });
  }
  assert.equal(units(allocation(true, 0).total), "0.00");
  assert.equal(units(1), "0.00000001");
});
const split = [
  ["Participant", 70000000],
  ["Partner", 20000000],
  ["AdGlance", 10000000],
].map(([role, amount]) => ({
  role,
  amount,
  status: "paid",
  paymentStatus: "Success",
  invoiceStatus: "Paid",
  fee: 0,
  senderBefore: 3 * ONE,
  senderAfter: 3 * ONE - amount,
  receiverBefore: 0,
  receiverAfter: amount,
}));
test("Only reconciled receipts enter the running total while a split is pending", () => {
  const job = {
    network: "devnet",
    shares: [split[0], { ...split[1], status: "checking" }, { ...split[2], status: "reserved" }],
    state: "settling",
  };
  assert.equal(stats({ ...sample, jobs: [job] }).n, 0);
  assert.deepEqual(settled([job]), { reader: 70000000, partner: 0, platform: 0, total: 70000000 });
  for (const invalid of [
    { paymentStatus: "Failed" },
    { invoiceStatus: "Open" },
    { fee: 1 },
    { senderAfter: 1 },
    { receiverAfter: 42 },
    { receiverBefore: null },
    { status: "checking" },
  ]) {
    assert.equal(settled([{ ...job, shares: [{ ...split[0], ...invalid }] }]).total, 0);
  }
});
test("Three fully settled responses reconcile to 2.10, 0.60 and 0.30 test CKB", () => {
  const jobs = [1, 2, 3].map((id) => ({ id, state: "paid", network: "devnet", shares: split }));
  assert.deepEqual(settled(jobs), allocation(true, 3));
  assert.equal(units(settled(jobs).reader), "2.10");
});
test("Direct devnet result requires a successful payer, never add unpaid or pending records", () => {
  const job = { state: "paid", network: "devnet", payerStatus: "Success", amount: ONE };
  assert.deepEqual(
    settled([
      job,
      { ...job, network: "local" },
      { ...job, state: "settling" },
      { ...job, payerStatus: "InFlight" },
    ]),
    allocation(false, 1),
  );
});

import { score, compare, lines, terms, exportComparison } from "../src/compare-core.js";
const full = { id: "B", value: 30, unit: "$", term: terms[0] },
  blank = { id: "A", value: null, term: terms.at(-1) };
test("Identical messages with reversed emphasis", () =>
  assert.deepEqual(lines("A"), lines("B").reverse()));
test("Score amount, unit and eligibility without guessing", () => {
  assert.equal(score(full).total, 2);
  assert.equal(score(blank).total, 0);
  assert.equal(score({ ...full, unit: "%" }).total, 1);
  assert.equal(score({ ...full, value: 3 }).total, 1);
  assert.equal(score({ ...full, term: terms[1] }).total, 1);
});
test("No result until both versions have answers", () => {
  assert.throws(() => compare([full]));
  assert.throws(() => compare([full, full]));
});
test("Keep display order stable and score the correct version", () => {
  for (const input of [
    [blank, full],
    [full, blank],
  ]) {
    const { best, cards } = compare(input);
    assert.equal(best.id, "B");
    assert.equal(cards[0].id, "A");
    assert.equal(cards[0].position, input.indexOf(blank) + 1);
    assert.equal(exportComparison(cards, false).split("\r\n").length, 3);
  }
  assert.equal(
    compare([
      { ...full, id: "A" },
      { ...blank, id: "B" },
    ]).best.id,
    "A",
  );
  assert.equal(compare([blank, { ...blank, id: "B" }]).best, null);
});
