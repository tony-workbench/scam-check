// Scam Check page. Replays one recorded real run (data/run.json): a user agent, Scam Check and Agent Memory over
// Fetch.ai, ASI:One reading each message. Every message shown is a real one from a public dataset; every verdict and
// reason comes from that run. The numbers come from data/proof.json. The pictures (img/) are generated icons.
const $ = (id) => document.getElementById(id);
const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let RUN, PROOF, S, at = 0, timers = [];
const STEPS = { 1: "fake_link", 2: "not_yours", 3: "job", 4: "real", 5: "caution" };
const CAUTION = "Don't act on this yet: check with the company yourself.";
const PIC = { lookalike: "hook", mismatch: "hook", sender_mismatch: "hook", code: "padlock", bait: "briefcase",
  prize_or_gift: "coin", job_or_task: "briefcase", investment_or_returns: "coin", money_waiting: "coin", item_or_rental: "key",
  untraceable: "coin", account_locked: "padlock", card_or_payment_problem: "bank", package_problem: "parcel",
  fine_debt_or_legal: "bank", security_alert: "padlock", new_domain: "sprout", not_yours: "notebook", own_domain: "envelope",
  nothing_asked: "envelope", unsure: "padlock", short_link: "hook", unregistered: "sprout" };
const KIND = { bank_delivery: ["parcel", "Bank & parcel"], job: ["briefcase", "Job offers"],
  account_locked: ["padlock", "Account locked"], crypto_investment: ["coin", "Crypto"], real: ["envelope", "Real messages"] };
const STAMP = { SCAM: ["SCAM", "SCAM"], "LOOKS REAL": ["LOOKS REAL", "REAL"], "NOT SURE": ["NOT SURE", "UNSURE"] };

// mark [a, b) ranges of a string with <b>
function marked(s, ranges) {
  let out = "", i = 0;
  for (const [a, b] of ranges || []) { out += esc(s.slice(i, a)) + `<b>${esc(s.slice(a, b))}</b>`; i = b; }
  return out + esc(s.slice(i));
}

// the message, with its links and the ask the model copied out of it highlighted
// some datasets stored "&lt;" for "<"; show the characters the person saw
function decode(t) { const d = document.createElement("textarea"); d.innerHTML = t; return d.value; }

function bubble(step) {
  const text = decode(step.user_says), ask = step.check?.read?.quotes?.ask;
  const good = step.check?.verdict === "LOOKS REAL";
  let html = esc(text);
  const tags = (h) => h.replace(/&lt;([A-Z_]+)&gt;/g, '<span class="tag">$1</span>');   // what the dataset masked
  const link = /((?:https?:\/\/|www\.)[^\s<]+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|xyz|top|info|cc|app|io)(?:\/[^\s<]*)?)/gi;
  html = html.replace(link, (m) => `<span class="lk ${good ? "good" : "bad"}">${m}</span>`);
  if (ask && !link.test(ask) && text.includes(ask)) html = html.replace(esc(ask), `<span class="ask">${esc(ask)}</span>`);
  return tags(html);
}

function proofHtml(step) {
  const rs = step.check.reasons, top = rs[0] || {};
  if (top.code === "lookalike") {
    const host = top.fake, real = top.real, lab = host.split(".")[0];
    return `<div class="dom fake"><span class="mark">✕</span><div>${marked(lab, top.marks)}${esc(host.slice(lab.length))}<small>the link in the message</small></div></div>` +
      `<div class="dom real"><span class="mark">✓</span><div>${marked(real.split(".")[0], top.real_marks)}${esc(real.slice(real.split(".")[0].length))}<small>${esc(brandName(top.brand))}'s real site</small></div></div>`;
  }
  const mine = rs.find((r) => r.code === "not_yours");
  if (mine) {
    const told = (step.memory?.banks || []).join(", ") || "?";
    return `<div class="vs"><div class="tile ok"><img src="img/notebook.jpg" alt=""><span class="k">You told me</span><span class="v">${esc(told)}</span></div>` +
      `<span class="ne">≠</span><div class="tile bad"><img src="img/bank.jpg" alt=""><span class="k">Message says</span><span class="v">${esc(brandName(mine.brand))}</span></div></div>`;
  }
  if (top.code === "own_domain") {
    const d = (step.user_says.match(/\b[a-z0-9-]+\.(?:com|net|org|co\.in|in)\b/i) || [""])[0];
    return `<div class="dom real"><span class="mark">✓</span><div>${esc(d)}<small>${esc(top.line)}</small></div></div>`;
  }
  return `<div class="vs one"><div class="tile ${top.level === "ok" ? "ok" : step.check.verdict === "NOT SURE" ? "warn" : "bad"}"><img src="img/${PIC[top.pic] || PIC[top.code] || "padlock"}.jpg" alt=""><span class="v">${esc(top.line)}</span></div></div>`;
}

function brandName(id) { return (PROOF.brand_names || {})[id] || id; }

function render(step, phase) {
  at = step;
  const stage = $("stage");
  const full = phase === undefined ? 4 : phase;   // 0 empty, 1 message, 2 link marked, 3 answer stamped, 4 proof
  stage.className = "stage";
  document.querySelectorAll(".rail button").forEach((b) => b.setAttribute("aria-current", Number(b.dataset.step) === step));
  const on = document.querySelector('.rail [aria-current="true"]');
  if (on) on.parentElement.scrollLeft = on.offsetLeft - 16;   // on a phone the row scrolls
  if (step === 6) { stage.classList.add("score-on"); score(); receipt(6); return; }
  const s = S[STEPS[step] || "fake_link"];
  $("from").textContent = "Forwarded message";
  $("bubble").innerHTML = bubble(s);
  const [word, cls] = STAMP[s.check.verdict];
  $("stamp").textContent = word;
  $("stamp").className = `stamp ${cls}`;
  $("caution").textContent = cls === "UNSURE" ? CAUTION : "";
  $("caution").hidden = cls !== "UNSURE";
  $("proof").innerHTML = proofHtml(s);
  const shown = s.check.reasons.find((r) => r.code === "not_yours" && r !== s.check.reasons[0] && s.check.reasons[0].code !== "lookalike")
    || s.check.reasons[0];   // the reason drawn big above; the others go below as chips
  // "can't confirm who sent it" only repeats the reason above it
  const rest = s.check.reasons.filter((r) => r !== shown && !(r.code === "unsure" && shown.code !== "unsure")).slice(0, 2);
  $("chips").innerHTML = rest.map((r) => `<li><img src="img/${PIC[r.pic] || PIC[r.code] || "padlock"}.jpg" alt="">${esc(r.line)}</li>`).join("");
  if (full >= 1) stage.classList.add("s-msg");
  if (full >= 2) stage.classList.add("s-link", "s-flow");
  if (full >= 3) stage.classList.add("s-stamp");
  if (full >= 4) stage.classList.add("s-proof");
  receipt(full >= 3 ? step : 0);
}

function receipt(step) {
  const P = PROOF, n = (v) => esc(Number(v) || 0);
  const text = {
    1: `Look-alikes of ${n(P.brands)} brands' real domains <i>· always flagged</i>`,
    2: `Agent Memory: you said it once <i>· every check after uses it</i>`,
    3: `The dataset hid the link <i>· caught from what it offers and asks</i>`,
    4: `${n(P.real_flagged)} of ${n(P.real_total)} real messages called scam`,
    5: `Nothing here code can check <i>· so it warns instead of guessing</i>`,
    6: `Warned = SCAM or NOT SURE <i>· real messages, picked by someone who never saw the rules</i>`,
  }[step];
  $("receipt").innerHTML = text ? `<span class="badge">${text}</span>` : "";
}

function score() {
  const P = PROOF;
  const flagged = P.real_flagged ? `<b>${P.real_flagged} of ${P.real_total}</b>` : `<i>0 of ${P.real_total}</i>`;
  $("big").innerHTML = `Warned on <em>${P.scams_warned} of ${P.scams_total}</em> real scams<br>${flagged} real messages called scam`;
  $("kinds").innerHTML = Object.entries(KIND).map(([k, [img, label]]) => {
    const [right, total] = P.blind[k] || [0, 0];
    const sub = k === "real" ? `${P.blind_strict[k] || 0} LOOKS REAL` : `${P.blind_strict[k] || 0} called SCAM`;
    return `<li class="${k === "real" ? "real" : ""}"><img src="img/${img}.jpg" alt=""><span class="n">${right}/${total}</span>` +
      `<span class="bar"><span style="width:${total ? (100 * right) / total : 0}%"></span></span><span class="k">${label}</span>` +
      `<span class="s">${sub}</span></li>`;
  }).join("");
}

function autoplay() {
  timers.forEach(clearTimeout);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return render(1);
  render(1, 0);
  timers = [400, 1500, 2700, 3600].map((t, i) => setTimeout(() => render(1, i + 1), t));
}

function fillBelow() {
  const addr = Object.keys(RUN.agents).find((k) => RUN.agents[k] === "Scam Check");
  $("addr").textContent = addr;
  $("chat-link").href = `https://asi1.ai/ai/${addr}`;
  $("run-steps").innerHTML = RUN.steps.map((s) => `<li><b>${esc(RUN.user)} → Scam Check</b>: “${esc(s.user_says)}”<br>${esc(s.reply)}</li>`).join("");
}

document.querySelectorAll(".rail button").forEach((b) => b.onclick = () => { timers.forEach(clearTimeout); render(Number(b.dataset.step)); });
document.addEventListener("keydown", (e) => {
  if (e.key === "ArrowRight") { timers.forEach(clearTimeout); render(Math.min(6, at + 1)); }
  if (e.key === "ArrowLeft") { timers.forEach(clearTimeout); render(Math.max(1, at - 1)); }
});

Promise.all(["data/run.json", "data/proof.json"].map((u) => fetch(u).then((r) => r.json())))
  .then(([run, proof]) => {
    RUN = run; PROOF = proof;
    S = Object.fromEntries(run.steps.map((s) => [s.id, s]));
    fillBelow();
    const want = parseInt(new URLSearchParams(location.search).get("step"));
    want ? render(want) : autoplay();
  })
  .catch(() => { document.querySelector(".headline").textContent = "Could not load the recorded run."; });
