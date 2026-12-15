// Eval Arena page: blind vote on recorded answers, leaderboard, answer browser. No libraries.
const KEY = "eval-arena-votes";
const $ = (id) => document.getElementById(id);
let data, queue = [], current = null, revealing = false;

const votes = () => JSON.parse(localStorage.getItem(KEY) || "[]");
const saveVotes = (v) => localStorage.setItem(KEY, JSON.stringify(v));
const fmt = (x, d) => (x === null || x === undefined ? "-" : x.toFixed(d));

// Same rule as arena/votes.py: K = 24, start 1000, both_bad counts as a tie.
function elo(vs) {
  const r = {}, n = {};
  for (const v of vs) {
    const ra = (r[v.a] ??= 1000), rb = (r[v.b] ??= 1000);
    const expected = 1 / (1 + 10 ** ((rb - ra) / 400));
    const actual = v.winner === "a" ? 1 : v.winner === "b" ? 0 : 0.5;
    r[v.a] = ra + 24 * (actual - expected);
    r[v.b] = rb - 24 * (actual - expected);
    n[v.a] = (n[v.a] || 0) + 1; n[v.b] = (n[v.b] || 0) + 1;
  }
  return Object.keys(r).map((m) => ({ model: m, elo: r[m], votes: n[m] })).sort((x, y) => y.elo - x.elo);
}

function showTab(name) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  document.querySelectorAll(".pane").forEach((p) => p.classList.toggle("on", p.id === name));
  if (name === "board") drawBoard();
}

function nextPair() {
  const done = new Set(votes().map((v) => v.pair));
  queue = data.pairs.filter((p) => !done.has(p.id));
  current = queue[0] || null;
  $("aname").textContent = $("bname").textContent = "";
  if (!current) {
    $("vprompt").textContent = "You have voted on every pair. The Leaderboard tab shows the result.";
    $("vcat").textContent = ""; $("atext").textContent = $("btext").textContent = "";
    return;
  }
  const task = data.tasks.find((t) => t.id === current.task);
  $("vcat").textContent = task.category;
  $("vprompt").textContent = task.prompt;
  $("atext").textContent = current.a_text;
  $("btext").textContent = current.b_text;
  $("vstatus").textContent = `${data.pairs.length - queue.length} of ${data.pairs.length} pairs voted.`;
}

async function vote(winner) {
  if (!current || revealing) return;
  const v = { pair: current.id, task: current.task, a: current.a, b: current.b, winner, time: new Date().toISOString() };
  saveVotes([...votes(), v]);
  // When the page is served by `python -m arena serve`, the vote is also saved on disk. On a static host this fails quietly.
  fetch("api/vote", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pair: v.pair, winner }) }).catch(() => {});
  revealing = true;
  $("aname").textContent = "· " + current.a;
  $("bname").textContent = "· " + current.b;
  setTimeout(() => { revealing = false; nextPair(); }, 1100);
}

function drawBoard() {
  const cats = data.categories;
  const head = `<tr><th>Model</th><th>Score</th>${cats.map((c) => `<th>${c}</th>`).join("")}<th>Median s</th><th>First token s</th><th>Tokens/s</th><th>Out tokens</th><th>Cost USD</th></tr>`;
  $("auto").innerHTML = head + data.leaderboard.map((e) => `<tr><td>${e.model}</td>
    <td class="bar"><span style="width:${(e.score * 100).toFixed(1)}%"></span>${fmt(e.score, 2)}</td>
    ${cats.map((c) => `<td>${fmt(e.by_category[c], 2)}</td>`).join("")}
    <td>${fmt(e.median_seconds, 2)}</td><td>${fmt(e.median_first_token_seconds, 2)}</td>
    <td>${fmt(e.median_tokens_per_second, 1)}</td><td>${e.output_tokens}</td><td>${fmt(e.cost_usd, 4)}</td></tr>`).join("");
  const vs = votes();
  const ranks = elo(vs);
  $("elo").innerHTML = "<tr><th>Model</th><th>Elo</th><th>Votes</th></tr>" +
    (ranks.length ? ranks.map((e) => `<tr><td>${e.model}</td><td>${e.elo.toFixed(0)}</td><td>${e.votes}</td></tr>`).join("")
      : `<tr><td colspan="3">No votes yet. Use the Blind vote tab.</td></tr>`);
  $("elonote").textContent = `${vs.length} votes, kept in this browser. Elo starts at 1000; a tie or "both bad" counts as half a win each.`;
}

function drawAnswers(id) {
  const task = data.tasks.find((t) => t.id === id);
  $("tasksel").value = id;
  $("aprompt").innerHTML = `<span class="cat">${task.category}</span> `;
  $("aprompt").append(task.prompt);
  const rows = data.results.filter((r) => r.task === id);
  $("alist").replaceChildren(...rows.map((r) => {
    const div = document.createElement("div");
    div.className = "ans";
    div.innerHTML = `<h3><span>${r.model}</span><span class="${r.score >= 1 ? "ok" : "no"}">grade ${fmt(r.score, 2)}</span>
      <span class="g">${r.grade_note}</span><span class="g">${fmt(r.seconds, 2)} s · ${r.output_tokens} tokens</span></h3>`;
    const pre = document.createElement("pre");
    pre.textContent = r.error ? "call failed: " + r.error : r.text;
    div.append(pre);
    return div;
  }));
}

async function main() {
  data = await (await fetch("data/run.json")).json();
  const m = data.meta || {};
  $("meta").textContent = m.note || "";
  $("tasksel").innerHTML = data.tasks.map((t) => `<option value="${t.id}">${t.id} · ${t.prompt.slice(0, 70)}</option>`).join("");
  $("tasksel").onchange = (e) => drawAnswers(e.target.value);
  document.querySelectorAll(".tab").forEach((b) => (b.onclick = () => { location.hash = b.dataset.tab; }));
  document.querySelectorAll("[data-w]").forEach((b) => (b.onclick = () => vote(b.dataset.w)));
  $("skip").onclick = () => { if (queue.length > 1) { data.pairs.push(data.pairs.splice(data.pairs.indexOf(current), 1)[0]); nextPair(); } };
  $("export").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(votes(), null, 1)], { type: "application/json" }));
    a.download = "eval-arena-votes.json"; a.click();
  };
  $("clear").onclick = () => { saveVotes([]); drawBoard(); nextPair(); };
  document.addEventListener("keydown", (e) => {
    if (!$("vote").classList.contains("on") || e.target.tagName === "SELECT") return;
    const w = { 1: "a", 2: "b", 3: "tie", 4: "both_bad" }[e.key];
    if (w) vote(w);
    if (e.key === "s" || e.key === "S") $("skip").click();
  });
  const route = () => {
    const [tab, arg] = (location.hash.slice(1) || "vote").split("=");
    showTab(["vote", "board", "answers"].includes(tab) ? tab : "vote");
    if (tab === "answers") drawAnswers(arg || data.tasks[0].id);
  };
  window.onhashchange = route;
  drawAnswers(data.tasks[0].id);
  nextPair();
  route();
  document.body.dataset.ready = "1";
}
main();
