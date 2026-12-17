export const terms = [
  "First order",
  "Any order",
  "Orders over $100",
  "Second order",
  "I don’t remember",
];
export const offer = "Save $30 on your first order.";
export const hook = "Hear every detail.";
export const lines = (id) => (id === "A" ? [hook, offer] : [offer, hook]);
export function score({ value, unit, term }) {
  const amount = value === 30 && unit === "$",
    condition = term === terms[0];
  return { amount, condition, total: Number(amount) + Number(condition) };
}
export function compare(answers) {
  if (answers.length !== 2 || !["A", "B"].every((id) => answers.some((a) => a.id === id)))
    throw new Error("Two different ads are required");
  const [a, b] = ["A", "B"].map((id) => {
    const position = answers.findIndex((a) => a.id === id),
      a = answers[position];
    return {
      ...a,
      position: position + 1,
      score: score(a),
      discount:
        a.value == null ? "I don’t remember" : a.unit === "$" ? "$" + a.value : a.value + "%",
    };
  });
  return {
    cards: [a, b],
    best: a.score.total === b.score.total ? null : a.score.total > b.score.total ? a : b,
  };
}
export function exportComparison(cards, pair) {
  return [
    "Version,Headline,Viewed in position,Discount recalled,Eligibility recalled,Amount correct,Condition correct,Details recalled,Viewers,Mode",
    ...cards.map((c) =>
      [
        c.id,
        lines(c.id)[0],
        c.position,
        c.discount,
        c.term,
        c.score.amount,
        c.score.condition,
        c.score.total,
        pair ? 2 : 1,
        "Local practice",
      ].join(","),
    ),
  ].join("\r\n");
}
