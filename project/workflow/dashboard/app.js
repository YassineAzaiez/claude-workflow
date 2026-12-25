const STAGES = [["planning","Spec"],["approval","Tasks"],["building","Coding"],["checks","Checks"],["pr","PR"],["merged","Merged"]];
const COLUMNS = [["todo","To do"],["progress","In progress"],["review","In review"],["done","Done"]];
const open = new Set();
let data = null;

const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const tokens = n => n >= 1e6 ? (n/1e6).toFixed(1)+"M" : n >= 1e3 ? Math.round(n/1e3)+"k" : String(n);
const money = u => `${tokens(u.tokens)} tokens · ≈ €${u.eur.toFixed(2)}`;
const when = t => t ? new Date(t).toLocaleString([], {month:"short", day:"numeric", hour:"2-digit", minute:"2-digit"}) : "–";
const done = r => r.tasks.filter(t => t.status === "review" || t.status === "done").length;
const bar = r => `<span class="bar"><i style="width:${r.tasks.length ? 100*done(r)/r.tasks.length : 0}%"></i></span>${done(r)}/${r.tasks.length}`;
const blocked = r => r.tasks.some(t => t.blocked);
const duration = r => {
  const m = Math.round((new Date(r.finished_at || data.generated_at) - new Date(r.created_at)) / 60000);
  return m < 60 ? m+"m" : Math.floor(m/60)+"h "+(m%60)+"m";
};
const issueLink = (r, n) => n && r.pr && r.pr.url ? `<a href="${esc(r.pr.url.replace(/pull\/\d+$/, "issues/"+n))}" target="_blank">#${n}</a>` : n ? `#${n}` : "";

function overview() {
  const total = data.runs.reduce((a, r) => ({tokens:a.tokens+r.usage.tokens, eur:a.eur+r.usage.eur}), {tokens:0, eur:0});
  const rows = [...data.runs].sort((a,b) => b.updated_at.localeCompare(a.updated_at)).map(r => `
    <tr onclick="location.hash='${esc(r.slug)}'">
      <td><b>${esc(r.title)}</b><div class="soft">${esc(r.now)}</div></td>
      <td>${blocked(r) ? '<span class="tag red">Blocked</span>' : esc((STAGES.find(s => s[0]===r.stage)||[])[1])}</td>
      <td>${bar(r)}</td><td>${money(r.usage)}</td><td>${when(r.updated_at)}</td></tr>`).join("");
  return `<div class="panel"><b>All features</b> <span class="soft">total ${money(total)}</span>
    <table><thead><tr><th>Feature</th><th>Stage</th><th>Progress</th><th>Cost</th><th>Updated</th></tr></thead>
    <tbody>${rows || '<tr><td colspan="5" class="soft">No runs yet. Start one with /run-workflow.</td></tr>'}</tbody></table></div>`;
}

function card(r, t) {
  const key = r.slug + ":" + t.n;
  const details = !open.has(key) ? "" : `
    <ul>${t.criteria.map(c => `<li>${esc(c)}</li>`).join("")}</ul>
    <div class="soft">Commits: ${esc(t.commits.join(", ") || "none")}<br>Files: ${esc(t.files || "–")}<br>
    Tests: ${esc(t.tests || "–")}<br>Failed checks: ${t.attempts}<br>Started ${when(t.started_at)} · ended ${when(t.ended_at)}</div>`;
  return `<div class="card ${t.blocked ? "blocked" : ""}" data-key="${esc(key)}">
    <div class="soft">${issueLink(r, t.issue) || "task " + t.n}</div><div><b>${esc(t.title)}</b></div>
    <span class="tag">${esc(t.mark)}</span>${t.blocked ? `<span class="tag red">Blocked</span><div>${esc(t.blocked)}</div>` : ""}
    <div class="soft">${money(t.usage)}</div>${details}</div>`;
}

function board(r) {
  const at = STAGES.findIndex(s => s[0] === r.stage);
  const steps = STAGES.map((s,i) => `<span class="${i < at || r.stage === "merged" ? "past" : i === at ? "here" : ""}">${i < at || r.stage === "merged" ? "✔" : i === at ? "●" : "○"} ${s[1]}</span>`).join("");
  const checks = r.checks ? `${r.checks.kind} ${r.checks.passed ? "passed" : "FAILED"}` : "not run";
  const review = r.review ? `${r.review.found} finding(s)` : "not done";
  const pr = r.pr ? (r.pr.url ? `<a href="${esc(r.pr.url)}" target="_blank">#${r.pr.number} ${esc(r.pr.state)}</a>` : esc(r.pr.state)) : "not opened";
  return `<p><a href="#">← All features</a></p>
    <div class="panel"><h1>${esc(r.title)}</h1>
      <div class="soft">${esc(r.branch || "no branch yet")} · feature ${issueLink(r, r.issue) || "issue not created"}</div>
      <p>${bar(r)} · ${money(r.usage)}</p><div class="steps">${steps}</div>
      <p><b>Now:</b> ${esc(r.now)}</p>
      ${(r.bugs || []).length ? `<p><b>Bugs fixed (${r.bugs.length}):</b> ${r.bugs.map(b => esc(b.title)).join(" · ")}</p>` : ""}
      <div class="soft">Checks: ${checks} · Review: ${review} · PR: ${pr}<br>
      Started ${when(r.created_at)} · Last update ${when(r.updated_at)} · Duration ${duration(r)}</div></div>
    <div class="board">${COLUMNS.map(([key, name]) => {
      const cards = r.tasks.filter(t => t.status === key);
      return `<section class="col"><h2>${name} (${cards.length})</h2>${cards.map(t => card(r, t)).join("")}</section>`;
    }).join("")}</div>`;
}

function render() {
  if (!data) return;
  const run = data.runs.find(r => r.slug === decodeURIComponent(location.hash.slice(1)));
  document.getElementById("title").textContent = data.project + " · workflow board";
  document.getElementById("meta").textContent = "refreshed " + new Date(data.generated_at).toLocaleTimeString()
    + (data.unpriced.length ? " · no price for " + data.unpriced.join(", ") : "") + " · costs are estimates";
  document.getElementById("main").innerHTML = run ? board(run) : overview();
}

async function refresh() {
  try {
    const response = await fetch("/api");
    if (!response.ok) throw new Error(await response.text());
    data = await response.json();
    render();
  } catch (error) {
    document.getElementById("meta").textContent = "cannot refresh: " + error.message;
  }
}

document.addEventListener("click", event => {
  const element = event.target.closest(".card");
  if (!element || event.target.closest("a")) return;
  const key = element.dataset.key;
  open.has(key) ? open.delete(key) : open.add(key);
  render();
});
window.addEventListener("hashchange", render);
refresh();
setInterval(refresh, 4000);
