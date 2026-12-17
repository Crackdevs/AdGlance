export const actions = [
  "Shop now",
  "Book now",
  "Sign up",
  "Learn more",
  "Get in touch",
  "Download",
  "Visit a store",
  "Other / not sure",
];
export const complete = (j) => ["paid", "returned"].includes(j.state);
export const closed = (j) => complete(j) || ["cancelled", "failed", "expired"].includes(j.state);
export function stats(s) {
  const rows = s.jobs.filter(complete),
    n = rows.length;
  const marked = rows.filter((j) => j.grade),
    graded = marked.length;
  const hit = marked.filter((j) => j.grade === "clear").length;
  const action = rows.filter((j) => j.action === s.action).length;
  const both = marked.filter((j) => j.grade === "clear" && j.action === s.action).length;
  const feedback = !n
    ? "Collect the first response to see what people remember."
    : graded < n
      ? "Score the remaining answers against your original message before comparing results."
      : hit < n && hit <= action
        ? "Make the offer more prominent. Try putting the specific benefit in the headline, then retest with new people."
        : action < n
          ? "Make the next step easier to spot. Use one clear button and tell people what happens when they click."
          : "Everyone here recalled the offer and identified the next step. Try a larger, fresh audience before increasing ad spend.";
  return { rows, n, graded, hit, action, both, feedback };
}
export const pct = (n, d) => (d ? Math.round((100 * n) / d) + "%" : "—");
export function plan(price, recruit, fixed) {
  const payout = 25 * 0.7;
  const variable = payout + 25 * recruit + 3.5;
  const contribution = +(price - variable).toFixed(2);
  return {
    payout,
    variable,
    contribution,
    breakEven: contribution > 0 ? Math.ceil(fixed / contribution) : null,
  };
}
export function csv(s) {
  const cell = (v) => {
    let str = String(v ?? "");
    if (/^[\s\u0000-\u001f]*[=+@-]/u.test(str)) str = "'" + str;
    return '"' + str.replaceAll('"', '""') + '"';
  };
  return (
    [
      [
        "Test",
        "Audience",
        "Target offer",
        "Intended action",
        "Participant",
        "Unaided recall",
        "Score",
        "Selected action",
        "Action matched",
        "Unclear",
        "Mode",
      ],
      ...stats(s).rows.map((j, i) => [
        s.title,
        s.audience,
        s.offer,
        s.action,
        i + 1,
        j.recall,
        j.grade || "Unscored",
        j.action,
        j.action === s.action ? "Yes" : "No",
        j.confusion,
        j.network,
      ]),
    ]
      .map((row) => row.map(cell).join(","))
      .join("\r\n") + "\r\n"
  );
}
export function save(name, content, type = "text/csv") {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([content], { type: type + ";charset=utf-8" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
export async function api(path, body, token) {
  let res;
  try {
    res = await fetch("/api/" + path, {
      method: body ? "POST" : "GET",
      cache: "no-store",
      headers: {
        ...(token ? { Authorization: "Bearer " + token } : {}),
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(15000),
    });
  } catch {
    throw Error("Can’t reach AdGlance. Check that the local server is running.");
  }
  let data;
  try {
    data = await res.json();
  } catch {
    throw Error(
      "The server sent an unreadable response. Check your connection and the latest result before retrying.",
    );
  }
  if (!res.ok) throw Error(data.error || "This request couldn’t be completed.");
  return data;
}
export async function jpeg(file) {
  if (
    !file ||
    file.size > 12 * 1024 ** 2 ||
    !["image/png", "image/jpeg", "image/webp"].includes(file.type)
  )
    throw Error("Choose a PNG, JPG or WebP image up to 12 MB.");
  let img;
  try {
    img = await createImageBitmap(file);
  } catch {
    throw Error("Unable to read this image. Try a JPG or PNG.");
  }
  const canvas = document.createElement("canvas"),
    scale = Math.min(1, 1440 / Math.max(img.width, img.height));
  canvas.width = Math.round(img.width * scale);
  canvas.height = Math.round(img.height * scale);
  if (Math.min(canvas.width, canvas.height) < 100) {
    img.close();
    throw Error("Choose a larger image with both sides at least 100 pixels.");
  }
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  img.close();
  return canvas.toDataURL("image/jpeg", 0.92).split(",")[1];
}

export const ONE = 100000000;
export function units(value) {
  return (value / ONE).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 8,
  });
}
export const stamp = (value) =>
  new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
    timeZoneName: "short",
  }).format(new Date(value));
export function allocation(partners, completed = 1) {
  const n = Number.isInteger(completed) && completed >= 0 ? completed : 0;
  return {
    total: n * ONE,
    reader: n * (partners ? 70000000 : ONE),
    partner: n * (partners ? 20000000 : 0),
    platform: n * (partners ? 10000000 : 0),
  };
}
// A split can remain partially paid. Count only receipts already reconciled by the server.
export function settled(jobs) {
  const sum = allocation(false, 0);
  for (const j of jobs) {
    if (j.network !== "devnet") continue;
    if (j.shares) {
      for (const p of j.shares) {
        const k = { Participant: "reader", Partner: "partner", AdGlance: "platform" }[p.role];
        if (
          !k ||
          ![p.senderBefore, p.senderAfter, p.receiverBefore, p.receiverAfter].every(
            Number.isSafeInteger,
          ) ||
          p.status !== "paid" ||
          p.paymentStatus !== "Success" ||
          p.invoiceStatus !== "Paid" ||
          !Number.isSafeInteger(p.amount) ||
          p.amount <= 0 ||
          p.fee !== 0 ||
          p.senderBefore - p.senderAfter !== p.amount ||
          p.receiverAfter - p.receiverBefore !== p.amount
        )
          continue;
        sum[k] += p.amount;
        sum.total += p.amount;
      }
    } else if (j.state === "paid" && j.payerStatus === "Success" && j.amount === ONE) {
      sum.reader += j.amount;
      sum.total += j.amount;
    }
  }
  return sum;
}
