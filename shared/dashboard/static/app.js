"use strict";
// BD Agent Suite Dashboard - page logic. Talks only to the local dashboard server on this computer.

// ---- key, theme, helpers ---------------------------------------------------------------------------------------------
const KEY = (() => {
  const fromUrl = new URLSearchParams(location.search).get("key");
  try { if (fromUrl) sessionStorage.setItem("bdKey", fromUrl); return fromUrl || sessionStorage.getItem("bdKey") || ""; }
  catch (e) { return fromUrl || ""; }
})();
if (location.search) history.replaceState(null, "", location.pathname + location.hash);

const store = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private window */ } },
};
const savedTheme = store.get("bdTheme");
if (savedTheme === "dark" || savedTheme === "light") document.documentElement.dataset.theme = savedTheme;

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmtSize = (n) => n < 1024 ? `${n} B` : n < 1048576 ? `${Math.round(n / 1024)} KB` : `${(n / 1048576).toFixed(1)} MB`;
const fmtWhen = (t) => t ? new Date(t * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "";
const fmtDur = (s) => s < 60 ? `${Math.max(1, Math.round(s))} s` : s < 3600 ? `${Math.floor(s / 60)} min ${Math.round(s % 60)} s` : `${Math.floor(s / 3600)} h ${Math.round((s % 3600) / 60)} min`;
const ago = (t) => { const s = Date.now() / 1000 - t; return s < 60 ? "just now" : s < 3600 ? `${Math.round(s / 60)} min ago` : s < 86400 ? `${Math.round(s / 3600)} h ago` : `${Math.round(s / 86400)} d ago`; };
const extOf = (name) => { const m = /\.([a-z0-9]{1,5})$/i.exec(name || ""); return m ? m[1].toLowerCase() : "file"; };
const baseName = (rel) => String(rel).split("/").pop();
const dirName = (rel) => String(rel).split("/").slice(0, -1).join("/");

const INDEX = { "bd-tax-agent": "TX", "bd-audit-prep-agent": "AU", "bd-business-review-agent": "BR" };
const STATUS = {
  running: ["run", "◷", "Running"], done: ["ok", "✓", "Done"], failed: ["bad", "✗", "Failed"], stopped: ["warn", "■", "Stopped"],
};
const chip = (status) => { const [cls, tick, label] = STATUS[status] || ["", "·", status]; return `<span class="chip ${cls}"><span class="tick" aria-hidden="true">${tick}</span>${esc(label)}</span>`; };

let OV = null, AGENT = null, VIEW = { name: "overview" }, POLL = null, TICK = null;

async function api(path, body, raw) {
  const opt = { headers: { "X-Key": KEY } };
  if (raw) { opt.method = "POST"; opt.body = raw; }
  else if (body !== undefined) { opt.method = "POST"; opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  let r;
  try { r = await fetch(path, opt); } catch (e) { throw new Error("The dashboard is not running. Open it again from its desktop shortcut."); }
  let data = {};
  try { data = await r.json(); } catch (e) { /* not JSON */ }
  if (r.status === 403) throw new Error("This dashboard link has expired. Open the dashboard again from its desktop shortcut.");
  if (!r.ok) throw new Error(data.error || `Something went wrong (error ${r.status}).`);
  return data;
}

function toast(msg, bad) {
  const t = $("#toast");
  t.textContent = msg; t.className = "toast" + (bad ? " bad" : ""); t.hidden = false;
  clearTimeout(toast.timer); toast.timer = setTimeout(() => (t.hidden = true), bad ? 7000 : 3500);
}

// ---- shell: top bar and rail -----------------------------------------------------------------------------------------
function agentState(a) {
  if (!a.installed) return a.licensed ? "" : "";
  if (!a.licensed) return "bad";
  if (a.running) return "run";
  return a.checks_ok ? "ok" : "warn";
}

function renderShell() {
  const L = OV.licence || {};
  const lp = $("#top-licence");
  const lcls = !L.ok ? "bad" : L.days_left !== null && L.days_left <= 14 ? "warn" : "ok";
  lp.className = `pill ${lcls}`;
  lp.innerHTML = `<span class="dot" aria-hidden="true"></span>${!L.client ? "No licence" : !L.ok ? "Licence not valid"
    : `<span class="long">${esc(L.type === "trial" ? "Trial" : "Licensed")} · </span>${esc(L.days_left)} days left`}`;
  lp.setAttribute("aria-label", `Licence: ${L.message || ""}`);

  const running = OV.agents.filter((a) => a.running);
  const rp = $("#top-running");
  rp.hidden = !running.length;
  if (running.length) {
    rp.innerHTML = `<span class="dot" aria-hidden="true"></span>${running.length === 1 ? esc(running[0].running.label) : `${running.length} tasks running`}`;
    rp.dataset.job = running[0].running.id;
  }

  const route = location.hash || "#/";
  const link = (href, inner, extraCls = "") => `<a href="${href}" class="${extraCls} ${route === href || (href !== "#/" && route.startsWith(href + "/")) ? "on" : ""}" ${route === href ? 'aria-current="page"' : ""}>${inner}</a>`;
  const agents = OV.agents.map((a) => link(`#/agent/${a.plugin}`,
    `<span class="idx">${esc(INDEX[a.plugin] || "··")}</span><span class="label" title="${esc(a.display)}">${esc(a.display)}</span><span class="status-dot ${agentState(a)}" aria-hidden="true"></span>`)).join("");
  $("#rail-links").innerHTML = `
    <div class="rail-group">${link("#/", `<span class="glyph" aria-hidden="true">${svgHome}</span><span class="label">Overview</span>`, "plain")}</div>
    <div class="rail-group"><p class="eyebrow rail-label">Agents</p>${agents}</div>
    <div class="rail-group"><p class="eyebrow rail-label">Practice</p>
      ${link("#/activity", `<span class="glyph" aria-hidden="true">${svgList}</span><span class="label">Activity</span>`, "plain")}
      ${link("#/licence", `<span class="glyph" aria-hidden="true">${svgKey}</span><span class="label">Licence</span>`, "plain")}
      ${link("#/updates", `<span class="glyph" aria-hidden="true">${svgRefresh}</span><span class="label">Updates</span>${updateItems().length ? '<span class="status-dot warn" title="Needs attention" aria-hidden="true"></span>' : ""}`, updateItems().length ? "" : "plain")}</div>`;
  $("#ver").textContent = `Dashboard ${OV.version}`;
}

const svgHome = '<svg viewBox="0 0 20 20" width="18" height="18"><path d="M3.5 9 10 3.8 16.5 9v7.2h-4.2v-4.5H7.7v4.5H3.5z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>';
const svgList = '<svg viewBox="0 0 20 20" width="18" height="18"><path d="M7 5.5h9M7 10h9M7 14.5h9M3.8 5.5h.01M3.8 10h.01M3.8 14.5h.01" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>';
const svgKey = '<svg viewBox="0 0 20 20" width="18" height="18"><circle cx="7" cy="10" r="3.4" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M10.4 10H17m-2.2 0v2.6M12.8 10v2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>';
const svgRefresh = '<svg viewBox="0 0 20 20" width="18" height="18"><path d="M15.8 8.2A6 6 0 0 0 4.6 6.7M4.2 11.8a6 6 0 0 0 11.2 1.5M4.3 3.6v3.3h3.3M15.7 16.4v-3.3h-3.3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const svgFolder = '<svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M2.8 5.5c0-.8.6-1.4 1.4-1.4h3.4l1.6 1.8h6.6c.8 0 1.4.6 1.4 1.4v7.3c0 .8-.6 1.4-1.4 1.4H4.2c-.8 0-1.4-.6-1.4-1.4z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>';
const svgUpload = '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><path d="M12 15.5V4.5m0 0-4 4m4-4 4 4M5 15v3.2c0 .7.6 1.3 1.3 1.3h11.4c.7 0 1.3-.6 1.3-1.3V15" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const svgSearch = '<svg viewBox="0 0 20 20" width="15" height="15" aria-hidden="true"><circle cx="9" cy="9" r="5.2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="m13 13 3.5 3.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>';

// ---- router ------------------------------------------------------------------------------------------------------------
function parseRoute() {
  const parts = (location.hash || "#/").slice(2).split("/").filter(Boolean);
  if (parts[0] === "agent" && parts[1]) return { name: "agent", plugin: parts[1], tab: parts[2] || "about" };
  if (parts[0] === "activity") return { name: "activity" };
  if (parts[0] === "licence") return { name: "licence" };
  if (parts[0] === "updates") return { name: "updates" };
  if (parts[0] === "job" && parts[1]) return { name: "job", id: parts[1] };
  return { name: "overview" };
}

let DASH_V = null;
async function refreshOverview() {
  OV = await api("/api/overview");
  // The dashboard replaced itself with a newer version (same address): load the new page.
  if (DASH_V && OV.version !== DASH_V) { location.reload(); return; }
  DASH_V = OV.version;
  renderShell();
}

async function route() {
  clearInterval(POLL);
  closeRail();
  VIEW = parseRoute();
  try { await refreshOverview(); }
  catch (e) { $("#main").innerHTML = `<div class="page"><div class="card empty"><strong>Cannot reach the dashboard</strong><span>${esc(e.message)}</span></div></div>`; return; }
  if (VIEW.name === "job") { showActivity(); openJob(VIEW.id); return; }
  if (VIEW.name === "agent") return showAgent(VIEW.plugin, VIEW.tab);
  if (VIEW.name === "activity") return showActivity();
  if (VIEW.name === "licence") return showLicence();
  if (VIEW.name === "updates") return showUpdates();
  return showOverview();
}

function startPolling(fn, ms) {
  clearInterval(POLL);
  POLL = setInterval(() => {
    if (document.hidden || !$("#drawer").hidden) return;
    const a = document.activeElement;
    if (a && ["INPUT", "TEXTAREA", "SELECT"].includes(a.tagName)) return;
    if ($(".btn-confirm")) return;
    fn();
  }, ms);
}

// ---- plain-language help on the agent page --------------------------------------------------------------------------
const TAB_HELP = {
  tasks: "One-click tasks run this agent's own tools on this computer. Pick any choices a task asks for, then click Run. Progress shows live, and the files it creates appear under Client files and History.",
  files: "Add client documents here: they are saved in the right folder of this agent. Below them, Outputs lists every report, workbook and document the agent has produced; click a name to open it.",
  history: "Every task run from this dashboard for this agent, newest first. Click a row to read its log and see the files it created.",
};
const tabIntro = (text) => `<p class="tab-intro">${esc(text)}</p>`;

function aboutPanel(d) {
  const a = d.about;
  if (!a) return `<div class="about"><p class="about-intro">${esc(d.summary)}</p></div>`;
  const caps = (a.capabilities || []).map((c) => `<div class="cap"><h3>${esc(c.title)}</h3><p>${esc(c.text)}</p>
      ${c.use ? `<span class="cap-use"><span class="faint">How:</span> ${esc(c.use)}</span>` : ""}</div>`).join("");
  const steps = (a.start || []).map((x) => `<li>${esc(x)}</li>`).join("");
  return `<div class="about">
    <p class="about-intro">${esc(a.intro)}</p>
    <h3 class="about-h">What it can do</h3>
    <div class="caps">${caps}</div>
    <h3 class="about-h">How to use it</h3>
    <ol class="steps">${steps}</ol>
    ${a.note ? `<p class="about-note">${esc(a.note)}</p>` : ""}
    <div class="row"><button class="btn btn-primary" data-tab="tasks">Go to tasks</button><button class="btn" data-tab="files">Add client files</button></div>
  </div>`;
}

function guideCard() {
  const open = store.get("bdGuide") !== "closed";
  const item = (t, x) => `<div class="guide-item"><h3>${t}</h3><p>${x}</p></div>`;
  return `<details class="card guide" ${open ? "open" : ""} id="guide">
    <summary><span class="guide-title">How this dashboard works</span><span class="faint">${open ? "Hide" : "Show"}</span></summary>
    <div class="guide-body">
      <p class="lede">Your control panel for the BD agents on this computer. Each agent does one area of work; the dashboard runs their everyday tasks, keeps their files in order and tells you what needs doing. Anything that needs reading or judgment is done by Claude.</p>
      <div class="guide-grid">
        ${item("Agents ready", "How many installed agents can work now. An agent is not ready when its setup is unfinished or it is not in your licence.")}
        ${item("Needs attention", "Everything you should look at, with a button that takes you to the fix: setup to finish, a failed task, an update, the licence.")}
        ${item("Agent cards", "One card per agent: what it is for, a few counts, its newest files. <b>Open agent</b> shows what it can do and how to use it.")}
        ${item("Tasks", "Buttons that run an agent's own tools on this computer, such as building a workbook or a report. You watch them run live.")}
        ${item("Client files", "Where you add a client's documents and open everything the agent has produced.")}
        ${item("Ask Claude", "For work that needs reading or judgment: processing invoices, a tax question, a memo. It opens Claude in that agent's folder.")}
        ${item("Activity", "Every task run from the dashboard, with its log, for all agents.")}
        ${item("Licence and Updates", "Which agents your firm may use and until when, and whether every agent is on its newest version.")}
      </div>
      <p class="hint">Client files never leave your agent folders. The dashboard runs on this computer only.</p>
    </div></details>`;
}

// ---- overview ------------------------------------------------------------------------------------------------------------
function attentionItems() {
  const items = [];
  const L = OV.licence || {};
  if (!L.ok) items.push({ sev: "bad", title: L.client ? "Licence not valid" : "No licence key on this computer", text: L.message, href: "#/licence", act: "Enter key" });
  else if (L.days_left !== null && L.days_left <= 14) items.push({ sev: "warn", title: `Licence ends in ${L.days_left} day(s)`, text: `${L.client} · ends ${L.expires}. Ask your provider for a renewal key.`, href: "#/licence", act: "View licence" });
  for (const a of OV.agents) {
    if (!a.installed) continue;
    if (!a.licensed) items.push({ sev: "bad", title: `${a.display} is not in your licence`, text: a.licence_message, href: "#/licence", act: "View licence" });
    else if (!a.checks_ok) items.push({ sev: "warn", title: `${a.display} needs setup`, text: a.checks_failed.join(" · "), href: `#/agent/${a.plugin}`, act: "Finish setup" });
  }
  items.push(...updateItems());
  const seen = new Set();
  for (const j of OV.jobs) {
    if (seen.has(j.plugin + j.action)) continue;
    seen.add(j.plugin + j.action);
    if (j.status === "failed" && Date.now() / 1000 - j.started < 7 * 86400)
      items.push({ sev: "bad", title: `Task failed: ${j.label}`, text: `${j.agent} · ${ago(j.started)}`, job: j.id, act: "View log" });
  }
  return items;
}

function showOverview() {
  AGENT = null;
  const installed = OV.agents.filter((a) => a.installed);
  const ready = installed.filter((a) => a.licensed && a.checks_ok);
  const items = attentionItems();
  const L = OV.licence || {};
  const today = new Date().toLocaleDateString([], { weekday: "long", month: "long", day: "numeric", year: "numeric" });

  const summary = `
    <section class="summary" aria-label="Summary">
      <div class="cell"><span class="value num">${ready.length}<small> / ${installed.length || 0}</small></span><span class="label">Agents ready</span><span class="note">${OV.agents.length - installed.length} not installed</span></div>
      <div class="cell"><span class="value num">${OV.counts.today}</span><span class="label">Tasks run today</span><span class="note">${OV.counts.running ? `${OV.counts.running} running now` : "None running"}</span></div>
      <div class="cell"><span class="value num ${items.length ? (items.some((i) => i.sev === "bad") ? "bad" : "warn") : "ok"}">${items.length}</span><span class="label">Need attention</span><span class="note">${OV.counts.failed_7d} failed task(s) in 7 days</span></div>
      <div class="cell"><span class="value num ${!L.ok ? "bad" : L.days_left <= 14 ? "warn" : ""}">${L.ok ? esc(L.days_left) : "–"}<small>${L.ok ? " days" : ""}</small></span><span class="label">Licence remaining</span><span class="note">${L.client ? `${esc(L.type === "trial" ? "Trial" : "Subscription")} · ends ${esc(L.expires)}` : "No key entered"}</span></div>
    </section>`;

  const attention = `
    <section class="card" aria-labelledby="att-h">
      <div class="card-head"><h2 id="att-h">Needs attention</h2><span class="faint num">${items.length} item(s)</span></div>
      ${items.length ? `<ul class="attention">${items.map((i) => `<li><span class="stripe ${i.sev}" aria-hidden="true"></span>
        <div class="what"><strong>${esc(i.title)}</strong><span>${esc(i.text)}</span></div>
        ${i.job ? `<button class="btn btn-sm" data-job="${esc(i.job)}">${esc(i.act)}</button>` : `<a class="btn btn-sm" href="${i.href}">${esc(i.act)}</a>`}</li>`).join("")}</ul>`
      : `<div class="all-clear"><span class="mark ok" aria-hidden="true">✓</span>Everything is set up and up to date.</div>`}
    </section>`;

  const cards = OV.agents.map((a) => {
    const idx = `<span class="idx">${esc(INDEX[a.plugin] || "··")}</span>`;
    if (!a.installed) return `<article class="card agent-card locked">
      <div class="card-head flat"><div class="who">${idx}<div><h3>${esc(a.display)}</h3><p>${a.licensed ? "Included in your licence, not installed on this computer." : "Not in your licence."}</p></div></div>
      <span class="chip">${a.licensed ? "Not installed" : "Not licensed"}</span></div>
      <div class="card-body">${a.licensed ? `Install it with <code>/bd-suite:setup</code> in the Claude app (Code tab).` : "Ask your provider to add it to your licence. You will receive a new key."}</div></article>`;
    const st = agentState(a);
    const stChip = st === "bad" ? `<span class="chip bad">Not licensed</span>` : st === "run" ? `<span class="chip run"><span class="tick">◷</span>Running</span>`
      : st === "warn" ? `<span class="chip warn">Needs setup</span>` : `<span class="chip ok"><span class="tick">✓</span>Ready</span>`;
    const latest = a.outputs.length ? a.outputs.slice(0, 3).map((o) => `<div class="file-name"><span class="ext ${extOf(o.rel)}">${esc(extOf(o.rel))}</span>
        <button class="link" data-open="${esc(a.plugin)}" data-rel="${esc(o.rel)}">${esc(baseName(o.rel))}</button><span class="faint num">${esc(o.when.slice(5))}</span></div>`).join("")
      : `<span class="faint">No output files yet.</span>`;
    return `<article class="card agent-card">
      <div class="card-head"><div class="who">${idx}<div><h3>${esc(a.display)}</h3><p>${esc(a.summary)}</p></div></div>${stChip}</div>
      <div class="figs">${a.stats.slice(0, 3).map((s) => `<div class="fig"><b>${esc(s.value)}</b><span>${esc(s.label)}</span></div>`).join("")}</div>
      <div class="latest"><p class="eyebrow">Newest outputs</p>${latest}</div>
      <div class="foot"><span class="faint num">v${esc(a.version)} · updated ${esc(a.updated)}${updateNote(a)}</span>
        <div class="row"><button class="btn btn-sm" data-open="${esc(a.plugin)}" data-rel="">${svgFolder}Folder</button><a class="btn btn-sm btn-primary" href="#/agent/${esc(a.plugin)}">Open agent</a></div></div>
    </article>`;
  }).join("");

  $("#main").innerHTML = `<div class="page">
    <div class="page-head"><div class="titles"><p class="eyebrow">${esc(today)}</p><h1>Practice overview</h1>
      <p class="lede">Run your agents' tasks, add client files and pick up the results. Anything that needs judgment goes to Claude.</p></div></div>
    ${guideCard()}${summary}${attention}
    <div class="section-head"><h2>Agents</h2></div>
    <div class="agents">${cards}</div>
    <div class="section-head"><h2>Recent activity</h2><a href="#/activity">All activity</a></div>
    <section class="card">${jobsTable(OV.jobs.slice(0, 8), true)}</section>
  </div>`;
  $("#guide").addEventListener("toggle", (e) => {
    store.set("bdGuide", e.target.open ? "open" : "closed");
    $(".guide summary .faint").textContent = e.target.open ? "Hide" : "Show";
  });
  startPolling(async () => { await refreshOverview(); if (VIEW.name === "overview") showOverview(); }, 15000);
}

function jobsTable(jobs, withAgent) {
  if (!jobs.length) return `<div class="empty"><strong>No tasks yet</strong><span>Tasks you run from an agent's page appear here with their log and the files they created.</span></div>`;
  return `<div class="table-wrap"><table><thead><tr><th>Task</th>${withAgent ? "<th>Agent</th>" : ""}<th class="num">Started</th><th class="num">Time</th><th>Result</th></tr></thead><tbody>
    ${jobs.map((j) => `<tr class="click" data-job="${esc(j.id)}" tabindex="0"><td><strong>${esc(j.label)}</strong>${Object.keys(j.values || {}).length ? `<span class="sub">${esc(Object.values(j.values).join(" · "))}</span>` : ""}</td>
    ${withAgent ? `<td><span class="idx">${esc(INDEX[j.plugin] || "··")}</span></td>` : ""}<td class="num">${esc(fmtWhen(j.started))}</td>
    <td class="num">${j.ended ? esc(fmtDur(j.ended - j.started)) : "–"}</td><td>${chip(j.status)}</td></tr>`).join("")}</tbody></table></div>`;
}

// ---- agent page ----------------------------------------------------------------------------------------------------------
function field(p) {
  const id = `f-${p.name}-${Math.random().toString(36).slice(2, 7)}`;
  if (p.type === "name") return `<label class="field" for="${id}"><span>${esc(p.label)}</span><input id="${id}" type="text" name="${esc(p.name)}" maxlength="60" autocomplete="off" spellcheck="false" placeholder="Letters, digits, - and _"></label>`;
  const opts = p.options.length ? `<option value="">Choose…</option>` + p.options.map((o) => `<option value="${esc(o.value)}">${esc(o.label)}</option>`).join("")
    : `<option value="">Nothing available yet</option>`;
  return `<label class="field" for="${id}"><span>${esc(p.label)}</span><select id="${id}" name="${esc(p.name)}" ${p.options.length ? "" : "disabled"}>${opts}</select></label>`;
}

const fieldValues = (box) => Object.fromEntries($$("[name]", box).filter((el) => el.name).map((el) => [el.name, el.value]));

async function showAgent(plugin, tab, keep) {
  let d;
  try { d = await api(`/api/agent?plugin=${encodeURIComponent(plugin)}`); }
  catch (e) { $("#main").innerHTML = `<div class="page"><div class="card empty"><strong>${esc(e.message)}</strong><a href="#/">Back to the overview</a></div></div>`; return; }
  const saved = keep ? { y: window.scrollY, search: $("#file-search")?.value || "" } : null;
  AGENT = d;
  tab = ["about", "tasks", "files", "history"].includes(tab) ? tab : "about";
  const idx = INDEX[d.plugin] || "··";
  const licensed = d.licensed;

  const banner = licensed ? "" : `<div class="banner"><span class="stripe" aria-hidden="true"></span>
    <div><strong>Not licensed.</strong> <span class="muted">${esc(d.licence_message)} Tasks, uploads and Ask Claude are switched off. Your client files are safe.</span></div>
    <a class="btn btn-sm" href="#/licence">Enter a key</a></div>`;

  // tasks
  const groups = {};
  d.actions.forEach((a) => (groups[a.group || "Tasks"] = groups[a.group || "Tasks"] || []).push(a));
  const tasks = Object.entries(groups).map(([g, list]) => `<p class="eyebrow group-label">${esc(g)}</p>` + list.map((a) => {
    const instant = (a.type || "run") !== "run";
    return `<div class="task" data-action="${esc(a.id)}">
      <div class="t-name">${esc(a.label)}${instant ? `<span class="tag-instant" title="Finishes straight away, no log">instant</span>` : ""}</div>
      ${a.help ? `<p class="t-help">${esc(a.help)}</p>` : ""}
      <div class="t-run"><button class="btn ${instant ? "" : "btn-run"}" data-run="${esc(a.id)}" ${a.confirm ? `data-confirm="${esc(a.confirm)}"` : ""} ${!licensed || (d.running && !instant) ? "disabled" : ""}>${instant ? "Do it" : "Run"}</button></div>
      ${a.params.length ? `<div class="fields">${a.params.map(field).join("")}</div>` : ""}
      <p class="t-result" aria-live="polite"></p></div>`;
  }).join("")).join("") || `<div class="empty"><strong>No one-click tasks</strong><span>Ask Claude in the panel on the right.</span></div>`;

  // files
  const uploads = d.uploads.map((u) => `<div class="upload" data-upload="${u.index}">
      <h3>${esc(u.label)}</h3>
      ${u.params.length ? `<div class="row">${u.params.map(field).join("")}</div>` : ""}
      <div class="drop" tabindex="0" role="button" aria-label="Choose files to add">${svgUpload}<span><strong>Drop files here</strong> or click to choose</span><small>PDF, Word, Excel, images · up to 300 MB each</small>
        <input type="file" multiple hidden ${licensed ? "" : "disabled"}></div>
      <p class="t-result" aria-live="polite"></p></div>`).join("");
  const outRows = d.outputs.map((o) => `<tr data-name="${esc(o.rel.toLowerCase())}"><td><div class="file-name"><span class="ext ${extOf(o.rel)}">${esc(extOf(o.rel))}</span>
      <div><button class="link" data-open="${esc(d.plugin)}" data-rel="${esc(o.rel)}">${esc(baseName(o.rel))}</button><span class="sub">${esc(dirName(o.rel))}</span></div></div></td>
      <td class="num">${esc(o.when)}</td><td class="num">${esc(fmtSize(o.size))}</td>
      <td class="num"><button class="btn btn-sm btn-ghost" data-open="${esc(d.plugin)}" data-rel="${esc(o.rel)}" data-reveal="1">Show in folder</button></td></tr>`).join("");
  const files = `${uploads ? `<div>${uploads}</div>` : ""}
    <div class="card-head ${uploads ? "" : "flat"}"><h3>Outputs</h3><label class="search" for="file-search">${svgSearch}<input id="file-search" type="text" placeholder="Filter files" aria-label="Filter output files"></label></div>
    ${d.outputs.length ? `<div class="table-wrap"><table><thead><tr><th>File</th><th class="num">Modified</th><th class="num">Size</th><th></th></tr></thead><tbody id="file-rows">${outRows}</tbody></table></div>`
      : `<div class="empty"><strong>No output files yet</strong><span>Reports, workbooks and documents the agent produces appear here.</span></div>`}`;

  const history = jobsTable(d.jobs, false);

  // side column
  const checks = `<ul class="checks">${d.checks.map((c) => `<li><span class="mark ${c.ok ? "ok" : "bad"}" aria-hidden="true">${c.ok ? "✓" : "!"}</span>
    <div>${esc(c.label)}<span class="visually-hidden">${c.ok ? " (done)" : " (needs action)"}</span>${c.fix ? `<span class="fix">${esc(c.fix)}</span>` : ""}</div></li>`).join("")}</ul>`;
  const figures = d.stats.length ? `<dl class="kv">${d.stats.map((s) => `<dt>${esc(s.label)}</dt><dd>${esc(s.value)}</dd>`).join("")}</dl>` : "";
  const ask = `<textarea id="prompt" aria-label="Question or instruction for Claude" placeholder="Ask a question or give an instruction…" ${licensed ? "" : "disabled"}></textarea>
    <div class="prompts">${d.prompts.map((p) => `<button class="prompt-chip" data-prompt="${esc(p)}" ${licensed ? "" : "disabled"}>${esc(p)}</button>`).join("")}</div>
    <div class="row">${d.claude_cli ? `<button class="btn btn-primary" id="ask" ${licensed ? "" : "disabled"}>Open in Claude Code</button>` : ""}<button class="btn" id="copy" ${licensed ? "" : "disabled"}>Copy prompt</button></div>
    <p class="hint">${d.claude_cli ? "Opens Claude Code in this agent's folder. " : ""}Or paste it in the Claude app, Code tab, with this agent's folder open.</p>`;

  const counts = { files: d.outputs.length, history: d.jobs.length };
  $("#main").innerHTML = `<div class="page">
    ${banner}
    <div class="page-head"><div class="titles">
      <div class="agent-title"><span class="idx">${esc(idx)}</span><h1>${esc(d.display)}</h1></div>
      <p class="lede">${esc(d.summary)}</p>
      <div class="meta-line"><span class="num">Version ${esc(d.version)}</span>${d.updated ? `<span>Updated ${esc(d.updated)}</span>` : ""}<span class="path">${esc(d.path)}</span></div></div>
      <div class="row">${d.running ? `<button class="btn" data-job="${esc(d.running.id)}"><span class="chip run"><span class="tick">◷</span>Running</span>${esc(d.running.label)}</button>` : ""}
        <button class="btn" data-open="${esc(d.plugin)}" data-rel="">${svgFolder}Open folder</button></div></div>
    <div class="work">
      <section class="card">
        <div class="tabs" role="tablist" aria-label="${esc(d.display)} sections">
          ${[["about", "About this agent"], ["tasks", "Tasks"], ["files", "Client files"], ["history", "History"]].map(([k, l]) => `<button role="tab" id="tab-${k}" aria-controls="panel" aria-selected="${tab === k}" tabindex="${tab === k ? 0 : -1}" data-tab="${k}">${l}${counts[k] !== undefined ? `<span class="count">${counts[k]}</span>` : ""}</button>`).join("")}
        </div>
        <div id="panel" role="tabpanel" aria-labelledby="tab-${tab}">${tab === "about" ? aboutPanel(d) : tab === "tasks" ? tabIntro(TAB_HELP.tasks) + tasks : tab === "files" ? tabIntro(TAB_HELP.files) + files : tabIntro(TAB_HELP.history) + history}</div>
      </section>
      <aside class="side">
        <section class="card"><div class="card-head"><h2>Ask Claude</h2></div><div class="card-body"><p class="side-help">For anything that needs reading or judgment. Type a request or pick an example, then open it in Claude.</p><div class="keybox">${ask}</div></div></section>
        <section class="card"><div class="card-head"><h2>Setup</h2>${d.checks.every((c) => c.ok) ? `<span class="chip ok"><span class="tick">✓</span>Complete</span>` : `<span class="chip warn">Action needed</span>`}</div><div class="card-body"><p class="side-help">What must be in place before the agent can work. Each item says how to fix it.</p>${checks}</div></section>
        ${figures ? `<section class="card"><div class="card-head"><h2>Key figures</h2></div><div class="card-body"><p class="side-help">A quick count of what is in this agent's folders right now.</p>${figures}</div></section>` : ""}
      </aside>
    </div></div>`;

  if (saved) {
    const s = $("#file-search");
    if (s && saved.search) { s.value = saved.search; filterFiles(saved.search); }
    window.scrollTo(0, saved.y);
  }
  startPolling(async () => { if (VIEW.name === "agent" && VIEW.plugin === plugin) { await refreshOverview(); showAgent(plugin, VIEW.tab, true); } }, 20000);
}

function filterFiles(q) {
  q = q.trim().toLowerCase();
  $$("#file-rows tr").forEach((tr) => (tr.hidden = q && !tr.dataset.name.includes(q)));
}

// ---- activity --------------------------------------------------------------------------------------------------------------
function showActivity() {
  AGENT = null;
  const sel = (id, label, opts) => `<label class="field" for="${id}"><span>${label}</span><select id="${id}">${opts}</select></label>`;
  $("#main").innerHTML = `<div class="page">
    <div class="page-head"><div class="titles"><h1>Activity</h1><p class="lede">Every task the dashboard ran, newest first. Open one to read its log and pick up the files it created.</p></div></div>
    <section class="card"><div class="card-body"><div class="row">
      ${sel("f-agent", "Agent", `<option value="">All agents</option>` + OV.agents.map((a) => `<option value="${esc(a.plugin)}">${esc(a.display)}</option>`).join(""))}
      ${sel("f-status", "Result", `<option value="">Any result</option><option value="running">Running</option><option value="done">Done</option><option value="failed">Failed</option><option value="stopped">Stopped</option>`)}
    </div></div><div id="act-table">${jobsTable(OV.jobs, true)}</div></section></div>`;
  const apply = () => {
    const a = $("#f-agent").value, s = $("#f-status").value;
    $("#act-table").innerHTML = jobsTable(OV.jobs.filter((j) => (!a || j.plugin === a) && (!s || j.status === s)), true);
  };
  $("#f-agent").addEventListener("change", apply);
  $("#f-status").addEventListener("change", apply);
}

// ---- licence -----------------------------------------------------------------------------------------------------------------
function ring(daysLeft, total, cls) {
  const r = 40, c = 2 * Math.PI * r, frac = Math.max(0, Math.min(1, total ? daysLeft / total : 0));
  return `<svg class="ring ${cls}" viewBox="0 0 96 96" role="img" aria-label="${esc(daysLeft)} days left">
    <circle class="track" cx="48" cy="48" r="${r}" fill="none" stroke-width="8"/>
    <circle class="bar" cx="48" cy="48" r="${r}" fill="none" stroke-width="8" stroke-linecap="round" stroke-dasharray="${(c * frac).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 48 48)"/>
    <text x="48" y="50" text-anchor="middle">${esc(Math.max(0, daysLeft))}</text><text class="unit" x="48" y="64" text-anchor="middle">DAYS LEFT</text></svg>`;
}

function showLicence() {
  AGENT = null;
  const L = OV.licence || {};
  const cls = !L.ok ? "bad" : L.days_left <= 14 ? "warn" : "";
  const total = L.type === "trial" ? 30 : 365;
  const hero = L.client ? `<div class="licence-hero">${ring(L.ok ? L.days_left : 0, Math.max(total, L.days_left || 0), cls)}
      <div class="keybox"><p class="eyebrow">${esc(L.type === "trial" ? "Trial licence" : "Subscription")}</p><h2>${esc(L.client)}</h2>
      <p class="muted">${esc(L.message)}</p>
      <dl class="kv"><dt>Licence ID</dt><dd class="mono">${esc(L.id)}</dd><dt>Ends</dt><dd>${esc(L.expires)}</dd><dt>Agents included</dt><dd>${esc((L.agents || []).length)} of ${OV.agents.length}</dd></dl></div></div>`
    : `<div class="empty"><strong>No licence key on this computer</strong><span>Paste the key your provider sent you below. It starts with BD1.</span></div>`;
  const coverage = `<table class="coverage"><thead><tr><th></th><th>Agent</th><th>In licence</th><th>On this computer</th></tr></thead><tbody>
    ${OV.agents.map((a) => `<tr><td><span class="idx">${esc(INDEX[a.plugin] || "··")}</span></td><td>${esc(a.display)}</td>
      <td>${(L.agents || []).includes(a.plugin) ? `<span class="chip ok"><span class="tick">✓</span>Included</span>` : `<span class="chip">Not included</span>`}</td>
      <td>${a.installed ? `<span class="faint num">v${esc(a.version)}</span>` : `<span class="faint">Not installed</span>`}</td></tr>`).join("")}</tbody></table>`;
  $("#main").innerHTML = `<div class="page">
    <div class="page-head"><div class="titles"><h1>Licence</h1><p class="lede">Your licence key says which agents this firm may use and until when. Reminders start 14 days before the end date. Client files are never changed by the licence check.</p></div></div>
    <section class="card">${hero}</section>
    <div class="work">
      <section class="card"><div class="card-head"><h2>Agents</h2></div><div class="table-wrap">${coverage}</div></section>
      <section class="card"><div class="card-head"><h2>${L.client ? "Enter a new key" : "Enter your key"}</h2></div><div class="card-body keybox">
        <label class="field" for="lic-key"><span>Licence key</span><textarea id="lic-key" spellcheck="false" autocomplete="off" placeholder="BD1.…"></textarea></label>
        <div class="row"><button class="btn btn-primary" id="lic-save">Save key</button></div><p class="t-result" id="lic-result" aria-live="polite"></p>
        <p class="hint">Renewals, added agents and trials all come as a new key from your provider.</p></div></section>
    </div></div>`;
}

// ---- updates -----------------------------------------------------------------------------------------------------------------
// Built from Claude's own plugin records on this computer (see bd_updates.py). Unknown values show no warning.
const TURN_ON_STEPS = ["Open the Claude app and go to <b>Customize &gt; Plugins &gt; Marketplaces</b>.",
  "Select <b>bd-agent-suite</b> and turn on <b>Auto-update</b>.",
  "From then on, new versions download each time you open Claude."];
const UPDATE_STEPS = ["In the Claude app go to <b>Customize &gt; Plugins &gt; Marketplaces</b>, select <b>bd-agent-suite</b> and click <b>Update marketplace</b>.",
  "Under <b>Installed plugins</b>, click <b>Update</b> next to each BD agent shown.",
  "Restart the Claude app."];
const INSTALL_STEPS = ["Nothing to do: while the dashboard is open, it installs downloaded updates into the agent folders by itself within a few minutes. Claude also installs them each time it starts.",
  "To install one straight away, open the agent's folder in the Claude app (<b>Code</b> tab) and start a new conversation.",
  "Claude tells you what changed the next time you work in that folder. Your client files are never changed by an update."];

function updateItems() {
  const U = (OV && OV.updates) || {};
  const items = [];
  if (U.auto_update === false) items.push({ sev: "warn", title: "Automatic updates are off", text: "New versions of your agents will not arrive by themselves.", href: "#/updates", act: "Turn on" });
  if (U.stale) items.push({ sev: "warn", title: `Not checked for updates in ${U.checked_days_ago} days`, text: "Newer versions of your agents may be waiting.", href: "#/updates", act: "Check now" });
  for (const a of (OV && OV.agents) || []) {
    const u = a.update;
    if (!a.installed || !a.licensed || !u) continue;
    if (u.state === "update_available") items.push({ sev: "warn", title: `${a.display}: version ${u.available} is available`, text: `This computer has version ${u.downloaded}. Update it in the Claude app.`, href: "#/updates", act: "How to update" });
    else if (u.state === "not_installed_yet") items.push({ sev: "warn", title: `${a.display}: update ready to install`, text: `Version ${u.downloaded} is downloaded and installs by itself within a few minutes (the folder runs ${u.folder}).`, href: "#/updates", act: "Details" });
  }
  return items;
}

function updateNote(a) {
  const u = a.update;
  if (!u) return "";
  if (u.state === "update_available") return ` · <a class="warn-text" href="#/updates">v${esc(u.available)} available</a>`;
  if (u.state === "not_installed_yet") return ` · <a class="warn-text" href="#/updates">v${esc(u.downloaded)} ready to install</a>`;
  return "";
}

function showUpdates() {
  AGENT = null;
  const U = OV.updates || {};
  const steps = (list) => `<ol class="steps">${list.map((x) => `<li>${x}</li>`).join("")}</ol>`;
  const autoChip = U.auto_update === true ? `<span class="chip ok"><span class="tick">✓</span>On</span>`
    : U.auto_update === false ? `<span class="chip warn">Off</span>` : `<span class="chip">Unknown</span>`;
  const checked = U.checked ? `Claude last checked for new versions ${U.checked_days_ago === 0 ? "today" : `${esc(U.checked_days_ago)} day(s) ago`} (${esc(String(U.checked).slice(0, 10))}).` : "";
  const auto = `<section class="card"><div class="card-head"><h2>Automatic updates</h2>${autoChip}</div><div class="card-body">
    ${U.auto_update === true ? `<p>New versions download by themselves each time you open Claude. ${checked}</p>`
      : U.auto_update === false ? `<p>Automatic updates are off on this computer, so new versions of your agents do not arrive by themselves. ${checked} To turn them on:</p>${steps(TURN_ON_STEPS)}`
      : `<p class="muted">The dashboard could not read Claude's plugin settings on this computer. Check them in the Claude app:</p>${steps(TURN_ON_STEPS)}`}
    ${U.stale ? `<p><strong>Newer versions may be waiting:</strong> follow <b>Update now</b> below to check.</p>` : ""}</div></section>`;
  const label = { up_to_date: ["ok", "✓", "Up to date"], update_available: ["warn", "", "Update available"], not_installed_yet: ["warn", "", "Ready to install"], unknown: ["", "", "Unknown"] };
  const rows = OV.agents.map((a) => {
    const u = a.update || {};
    let [cls, tick, text] = a.installed ? (label[u.state] || label.unknown) : ["", "", "Not installed"];
    if (a.installed && u.state === "up_to_date" && U.stale) [cls, tick, text] = ["warn", "", "Not checked recently"];
    const v = (x) => x ? `<span class="num">${esc(x)}</span>` : `<span class="faint">–</span>`;
    return `<tr><td><span class="idx">${esc(INDEX[a.plugin] || "··")}</span></td><td>${esc(a.display)}</td>
      <td>${a.installed ? v(u.folder || a.version) : v(null)}</td><td>${v(u.downloaded)}</td><td>${v(u.available)}</td>
      <td><span class="chip ${cls}">${tick ? `<span class="tick">${tick}</span>` : ""}${esc(text)}</span></td></tr>`;
  }).join("");
  const anyAvail = OV.agents.some((a) => a.installed && a.update && a.update.state === "update_available");
  const anyReady = OV.agents.some((a) => a.installed && a.update && a.update.state === "not_installed_yet");
  $("#main").innerHTML = `<div class="page">
    <div class="page-head"><div class="titles"><h1>Updates</h1><p class="lede">Your agents receive regular improvements: new tax rates and rules, fixes and new features. Updates never change your client files.</p></div></div>
    ${auto}
    <section class="card"><div class="card-head"><h2>Your agents</h2></div><div class="table-wrap"><table class="coverage">
      <thead><tr><th></th><th>Agent</th><th>In its folder</th><th>Downloaded</th><th>Available</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table></div>
      <div class="card-body"><p class="hint"><b>Downloaded</b> is the version Claude has fetched. <b>In its folder</b> is the version the agent runs: it catches up the next time you start a conversation in that folder. <b>Available</b> is the newest version Claude knows about.</p></div></section>
    <div class="work">
      <section class="card"><div class="card-head"><h2>Update now</h2>${anyAvail || U.stale ? `<span class="chip warn">Needed</span>` : ""}</div><div class="card-body">${steps(UPDATE_STEPS)}</div></section>
      <section class="card"><div class="card-head"><h2>Installing downloaded updates</h2>${anyReady ? `<span class="chip warn">Needed</span>` : ""}</div><div class="card-body">${steps(INSTALL_STEPS)}</div></section>
    </div></div>`;
}

// ---- actions -------------------------------------------------------------------------------------------------------------------
async function run(btn) {
  const box = btn.closest(".task");
  const out = $(".t-result", box);
  const instant = btn.textContent.trim() === "Do it";
  if (btn.dataset.confirm && !btn.classList.contains("btn-confirm")) {
    btn.classList.add("btn-confirm"); btn.textContent = "Click again to run";
    out.className = "t-result warn"; out.textContent = btn.dataset.confirm;
    setTimeout(() => { if (btn.isConnected && btn.classList.contains("btn-confirm")) { btn.classList.remove("btn-confirm"); btn.textContent = "Run"; out.textContent = ""; } }, 8000);
    return;
  }
  btn.disabled = true; out.className = "t-result"; out.textContent = instant ? "Working…" : "Starting…";
  try {
    const r = await api("/api/run", { plugin: AGENT.plugin, action: btn.dataset.run, values: fieldValues(box) });
    if (r.job) { out.textContent = ""; openJob(r.job.id); }
    else { out.className = "t-result ok"; out.textContent = r.message; setTimeout(() => showAgent(AGENT.plugin, VIEW.tab, true), 1400); }
  } catch (e) { out.className = "t-result bad"; out.textContent = e.message; }
  finally { btn.disabled = false; if (btn.classList.contains("btn-confirm")) { btn.classList.remove("btn-confirm"); btn.textContent = "Run"; } }
}

async function upload(box, files) {
  const out = $(".t-result", box);
  const vals = JSON.stringify(fieldValues(box));
  let n = 0;
  for (const f of files) {
    out.className = "t-result"; out.textContent = `Adding ${f.name} (${n + 1} of ${files.length})…`;
    try {
      const q = new URLSearchParams({ plugin: AGENT.plugin, upload: box.dataset.upload, values: vals, name: f.name });
      await api(`/api/upload?${q}`, undefined, f);
      n++;
    } catch (e) { out.className = "t-result bad"; out.textContent = `${f.name}: ${e.message}`; return; }
  }
  out.className = "t-result ok"; out.textContent = `Added ${n} file(s).`;
  toast(`Added ${n} file(s) to ${AGENT.display}.`);
}

// ---- job drawer -----------------------------------------------------------------------------------------------------------------
let JOB = null;
function openJob(id) {
  JOB = { id, offset: 0, text: "", job: null, lastFocus: document.activeElement };
  $("#drawer-log").innerHTML = ""; $("#drawer-after").innerHTML = ""; $("#drawer-status").innerHTML = "";
  $("#drawer").hidden = false;
  $("#drawer-close").focus();
  pollJob();
  clearInterval(TICK);
  TICK = setInterval(renderJobStatus, 1000);
}

function colorLog(text) {
  return text.split("\n").map((line) => {
    const e = esc(line);
    if (/^\$ |^\(folder:/.test(line)) return `<span class="l-cmd">${e}</span>`;
    if (/\b(error|traceback|exception|failed|\[fail\])\b|exit code [1-9]/i.test(line)) return `<span class="l-err">${e}</span>`;
    if (/\b(warn(ing)?|\[warn\]|licence:)/i.test(line)) return `<span class="l-warn">${e}</span>`;
    if (/\[ok\]|\bpassed\b|exit code 0\b|\bready\b/i.test(line)) return `<span class="l-ok">${e}</span>`;
    return e;
  }).join("\n");
}

function renderJobStatus() {
  if (!JOB || !JOB.job) return;
  const j = JOB.job;
  const elapsed = (j.ended || Date.now() / 1000) - j.started;
  const msg = j.status === "running" ? `Working for ${fmtDur(elapsed)}. You can close this panel; the task keeps running.`
    : j.status === "done" ? `Finished in ${fmtDur(elapsed)}.`
    : j.status === "failed" ? `Stopped with an error after ${fmtDur(elapsed)}. The red lines in the log show what went wrong.`
    : `Stopped after ${fmtDur(elapsed)}.`;
  $("#drawer-status").innerHTML = `${chip(j.status)}<span>${esc(msg)}</span>`;
}

async function pollJob() {
  if (!JOB) return;
  const id = JOB.id;
  let r;
  try { r = await api(`/api/job?id=${encodeURIComponent(id)}&offset=${JOB.offset}`); }
  catch (e) { $("#drawer-status").textContent = e.message; return; }
  if (!JOB || JOB.id !== id) return;
  const j = r.job || {};
  JOB.job = j;
  const log = $("#drawer-log");
  if (r.text) {
    const atEnd = log.scrollTop + log.clientHeight >= log.scrollHeight - 40;
    JOB.text += r.text; JOB.offset = r.offset;
    log.innerHTML = colorLog(JOB.text);
    if (atEnd) log.scrollTop = log.scrollHeight;
  }
  $("#drawer-agent").textContent = j.agent || "";
  $("#drawer-title").textContent = j.label || "Task";
  $("#drawer-sub").textContent = `Started ${fmtWhen(j.started)}${Object.keys(j.values || {}).length ? " · " + Object.values(j.values).join(" · ") : ""}`;
  $("#drawer-stop").hidden = j.status !== "running";
  renderJobStatus();
  if (j.status === "running") { JOB.timer = setTimeout(pollJob, 1000); return; }
  const created = (j.created || []);
  const files = created.length ? `<section class="card"><div class="card-head"><h3>Files created</h3><span class="faint num">${created.length}</span></div><div class="table-wrap"><table><tbody>
    ${created.map((o) => `<tr><td><div class="file-name"><span class="ext ${extOf(o.rel)}">${esc(extOf(o.rel))}</span><div><button class="link" data-open="${esc(j.plugin)}" data-rel="${esc(o.rel)}">${esc(baseName(o.rel))}</button><span class="sub">${esc(dirName(o.rel))}</span></div></div></td>
      <td class="num"><button class="btn btn-sm btn-ghost" data-open="${esc(j.plugin)}" data-rel="${esc(o.rel)}" data-reveal="1">Show in folder</button></td></tr>`).join("")}</tbody></table></div></section>` : "";
  const next = j.status === "done" && j.claude_next ? `<div class="next"><div><p class="eyebrow">Next step for Claude</p><p>${esc(j.claude_next)}</p></div><button class="btn btn-primary" data-next="${esc(j.claude_next)}" data-plugin="${esc(j.plugin)}">Use this prompt</button></div>`
    : j.status === "failed" ? `<div class="next"><div><p class="eyebrow">Get help</p><p>Claude can read this log, explain the error in plain words and fix the cause.</p></div><button class="btn btn-primary" data-next="The dashboard task '${esc(j.label)}' failed. Read its log in ~/.bd-agent-suite/jobs/${esc(j.id)}.log, explain the error in plain words and fix the cause." data-plugin="${esc(j.plugin)}">Ask Claude</button></div>` : "";
  $("#drawer-after").innerHTML = next + files;
}

function closeDrawer() {
  if (JOB) clearTimeout(JOB.timer);
  clearInterval(TICK);
  const back = JOB && JOB.lastFocus;
  JOB = null; $("#drawer").hidden = true;
  if (VIEW.name === "job") { location.hash = "#/activity"; return; }
  if (VIEW.name === "agent") showAgent(VIEW.plugin, VIEW.tab, true).then(() => back && back.isConnected && back.focus());
  else route();
}

// ---- rail on small screens -------------------------------------------------------------------------------------------------------
function closeRail() { $("#rail").classList.remove("open"); $("#rail-toggle").setAttribute("aria-expanded", "false"); }

// ---- events ------------------------------------------------------------------------------------------------------------------------
document.addEventListener("click", async (ev) => {
  const t = ev.target.closest("button, tr[data-job], .drop, a");
  if (!t) return;
  if (t.matches(".drop")) { const i = $("input", t); if (!i.disabled) i.click(); return; }
  if (t.tagName === "A") return;
  if (t.dataset.open !== undefined) {
    try { await api("/api/open", { plugin: t.dataset.open, rel: t.dataset.rel, reveal: !!t.dataset.reveal }); toast(t.dataset.reveal ? "Shown in its folder." : t.dataset.rel ? "Opening the file…" : "Opening the folder…"); }
    catch (e) { toast(e.message, true); }
    return;
  }
  if (t.dataset.tab) { location.hash = `#/agent/${AGENT.plugin}/${t.dataset.tab}`; return; }
  if (t.dataset.run) return run(t);
  if (t.dataset.job) return openJob(t.dataset.job);
  if (t.dataset.prompt) { const p = $("#prompt"); p.value = t.dataset.prompt; p.focus(); return; }
  if (t.dataset.next) {
    const plugin = t.dataset.plugin, text = t.dataset.next;
    if (JOB) clearTimeout(JOB.timer);
    clearInterval(TICK); JOB = null; $("#drawer").hidden = true;
    if (VIEW.name !== "agent" || VIEW.plugin !== plugin) { location.hash = `#/agent/${plugin}`; await new Promise((r) => setTimeout(r, 450)); }
    const p = $("#prompt"); if (p) { p.value = text; p.focus(); p.scrollIntoView({ block: "center" }); }
    return;
  }
  switch (t.id) {
    case "copy": {
      const text = $("#prompt").value.trim();
      if (!text) return toast("Type a question or pick one of the suggestions first.", true);
      try { await navigator.clipboard.writeText(text); toast("Copied. Paste it in Claude with this agent's folder open."); }
      catch (e) { $("#prompt").select(); toast("Press Ctrl+C to copy the selected text."); }
      return;
    }
    case "ask": {
      const text = $("#prompt").value.trim();
      if (!text) return toast("Type a question or pick one of the suggestions first.", true);
      try { toast((await api("/api/claude", { plugin: AGENT.plugin, prompt: text })).message); } catch (e) { toast(e.message, true); }
      return;
    }
    case "lic-save": {
      const out = $("#lic-result");
      try { out.className = "t-result ok"; out.textContent = (await api("/api/licence", { key: $("#lic-key").value })).message; toast("Licence key saved."); setTimeout(route, 1000); }
      catch (e) { out.className = "t-result bad"; out.textContent = e.message; }
      return;
    }
    case "drawer-close": return closeDrawer();
    case "drawer-stop": if (JOB) await api("/api/stop", { id: JOB.id }).catch((e) => toast(e.message, true)); return;
    case "top-running": return openJob(t.dataset.job);
    case "theme": {
      const dark = document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
      const next = dark ? "light" : "dark";
      document.documentElement.dataset.theme = next; store.set("bdTheme", next);
      return;
    }
    case "rail-toggle": {
      const open = !$("#rail").classList.contains("open");
      $("#rail").classList.toggle("open", open); t.setAttribute("aria-expanded", String(open));
      return;
    }
  }
});

document.addEventListener("input", (ev) => { if (ev.target.id === "file-search") filterFiles(ev.target.value); });
document.addEventListener("change", (ev) => {
  if (ev.target.matches(".drop input[type=file]")) { upload(ev.target.closest(".upload"), [...ev.target.files]); ev.target.value = ""; }
});
document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape") { if (!$("#drawer").hidden) closeDrawer(); else closeRail(); }
  if ((ev.key === "Enter" || ev.key === " ") && ev.target.matches(".drop, tr[data-job]")) {
    ev.preventDefault();
    if (ev.target.matches(".drop")) { const i = $("input", ev.target); if (!i.disabled) i.click(); }
    else openJob(ev.target.dataset.job);
  }
  if ((ev.key === "ArrowRight" || ev.key === "ArrowLeft") && ev.target.matches('[role="tab"]')) {
    const tabs = $$('[role="tab"]'), i = tabs.indexOf(ev.target);
    const n = tabs[(i + (ev.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    n.focus(); n.click();
  }
});
["dragover", "dragleave", "drop"].forEach((type) => document.addEventListener(type, (ev) => {
  const drop = ev.target.closest && ev.target.closest(".drop");
  if (!drop) return;
  ev.preventDefault();
  drop.classList.toggle("over", type === "dragover");
  if (type === "drop" && !$("input", drop).disabled) upload(drop.closest(".upload"), [...ev.dataTransfer.files]);
}));
$("#drawer").addEventListener("click", (ev) => { if (ev.target.id === "drawer") closeDrawer(); });
window.addEventListener("hashchange", route);
setInterval(() => api("/api/ping").catch(() => {}), 30000);
route();
