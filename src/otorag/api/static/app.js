"use strict";
const $ = (s) => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v);
  }
  n.append(...kids);   // textos siempre como nodos de texto: sin HTML inyectado
  return n;
};

const EXAMPLES = [
  "¿Cómo se trata el VPPB del canal posterior?",
  "¿Qué es la maniobra de Dix-Hallpike?",
  "Should clinicians order imaging for typical BPPV?",
  "¿Cuáles son las señales de alarma de un vértigo central?",
  "¿Cómo se trata la neuritis vestibular?",
  "¿Cuál es la capital de Francia?",
];
const LABEL = { bm25: "BM25", dense: "Vectores", rrf: "RRF", rerank: "Reranker", verify: "Verificación" };
const state = { compare: false, mode: "hybrid", cited: new Set(), data: null, attempt: 0, stage: null, active: null };

/* ---------- entrada ---------- */
const chips = $("#chips");
EXAMPLES.forEach((t) => chips.append(el("button", { class: "chip", type: "button", onclick: () => { $("#q").value = t; ask(); } }, t)));
document.querySelectorAll(".seg button").forEach((b) => b.addEventListener("click", () => {
  state.mode = b.dataset.mode;
  document.querySelectorAll(".seg button").forEach((x) => x.setAttribute("aria-checked", String(x === b)));
}));
$("#form").addEventListener("submit", (e) => { e.preventDefault(); ask(); });
$("#q").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(); } });

/* ---------- consulta ---------- */
async function ask() {
  const question = $("#q").value.trim();
  if (question.length < 3) return;
  const rerank = $("#rerank").checked;
  document.body.classList.add("loading");
  $("#go").disabled = true;
  $("#answer").replaceChildren();
  $("#alarm")?.remove();
  showWaiting(rerank);
  try {
    const r = await fetch("/ask", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ question, mode: state.mode, rerank }) });
    if (!r.ok) throw new Error(`Error ${r.status}`);
    state.data = await r.json();
    state.cited = new Set(state.data.citations.map((c) => c.id));
    state.attempt = state.data.trace.length - 1;
    await renderResult();
  } catch (err) {
    $("#pipe").hidden = true;
    $("#answer").replaceChildren(el("p", { class: "err" }, `No se pudo consultar: ${err.message}`));
  } finally {
    document.body.classList.remove("loading");
    $("#go").disabled = false;
  }
}

function stageKeys(step) {
  const keys = ["bm25", "dense", "rrf", "rerank"].filter((k) => step.stages && step.stages[k]);
  return [...keys, "verify"];
}

function showWaiting(rerank) {
  const keys = state.mode === "hybrid" ? ["bm25", "dense", "rrf"] : [state.mode];
  if (rerank) keys.push("rerank");
  keys.push("verify");
  const pipe = $("#pipe");
  pipe.hidden = false;
  const clock = el("p", { class: "qline" }, "Recuperando… 0 s");
  const t0 = Date.now();
  const tick = setInterval(() => {
    if (!clock.isConnected) return clearInterval(tick);
    clock.textContent = `Recuperando… ${Math.floor((Date.now() - t0) / 1000)} s` + (rerank ? " · el reranker tarda ~8 s" : "");
  }, 500);
  pipe.replaceChildren(clock,
    el("div", { class: "stages" }, ...keys.map((k) => el("div", { class: "stg wait" }, LABEL[k], el("span", { class: "n" }, "…")))));
}

/* ---------- resultado ---------- */
async function renderResult() {
  const d = state.data;
  await renderPipe(true);
  renderAnswer(d);
  if (d.citations.length) {
    openCitation(d.citations[0]);
  } else {
    $("#page").hidden = true;
    $("#vempty").hidden = false;
    $("#vmeta").textContent = "sin cita: no hubo evidencia";
  }
}

async function renderPipe(animate) {
  const d = state.data, step = d.trace[state.attempt];
  const keys = stageKeys(step);
  const pipe = $("#pipe");
  const kids = [];
  if (d.trace.length > 1) {
    kids.push(el("div", { class: "attempts" }, ...d.trace.map((t, i) =>
      el("button", { type: "button", "aria-pressed": String(i === state.attempt),
        onclick: () => { state.attempt = i; state.stage = null; renderPipe(false); } },
        `Intento ${t.attempt}${t.sufficient ? " ✓" : " ✗"}`))));
  }
  kids.push(el("p", { class: "qline" }, `consulta: ${step.query}`));
  const strip = el("div", { class: "stages" });
  const detail = el("div");
  keys.forEach((k, i) => {
    const n = k === "verify" ? (step.best_score == null ? "—" : step.best_score.toFixed(2)) : `${step.stages[k].length}`;
    const b = el("button", { type: "button", class: "stg" + (animate ? "" : " on"), "aria-pressed": String(state.stage === k),
      onclick: () => { state.stage = state.stage === k ? null : k; renderPipe(false); } },
      LABEL[k], el("span", { class: "n" }, n));
    if (state.stage === k) b.classList.add("sel");
    strip.append(b);
    if (animate) setTimeout(() => b.classList.add("on", "pop"), 220 * (i + 1));
  });
  kids.push(strip, detail);
  const cmpKeys = keys.filter((k) => k !== "verify");
  if (cmpKeys.length > 1) {
    kids.push(el("button", { type: "button", class: "cmpbtn", "aria-pressed": String(state.compare),
      onclick: () => { state.compare = !state.compare; renderPipe(false); } }, "Comparar etapas"));
    if (state.compare) kids.push(compare(step, cmpKeys));
  }
  pipe.hidden = false;
  pipe.replaceChildren(...kids);
  if (state.stage) detail.replaceWith(stageDetail(step, state.stage));
  if (animate) await new Promise((r) => setTimeout(r, 220 * (keys.length + 1)));
}

function compare(step, keys) {
  return el("div", { class: "cmp" }, ...keys.map((k) => el("div", {}, el("h4", {}, LABEL[k]),
    el("ol", { class: "hits" }, ...step.stages[k].slice(0, 5).map((h, i) =>
      el("li", { class: state.cited.has(h.id) ? "cited" : "" },
        el("span", { class: "rk" }, String(i + 1)), el("span", {}, `${h.source}, p. ${h.page}`),
        el("span", { class: "sc" }, h.score.toFixed(3))))))));
}

function stageDetail(step, k) {
  if (k === "verify") {
    return el("p", { class: "meta" }, step.best_score == null
      ? "Sin pasajes recuperados."
      : `Mejor score ${step.best_score.toFixed(2)} ${step.sufficient ? "≥" : "<"} umbral ${step.min_score}: evidencia ${step.sufficient ? "suficiente" : "insuficiente"}.`);
  }
  return el("ol", { class: "hits" }, ...step.stages[k].map((h, i) =>
    el("li", { class: state.cited.has(h.id) ? "cited" : "" },
      el("span", { class: "rk" }, String(i + 1)),
      el("span", {}, `${h.source}, p. ${h.page}`),
      el("span", { class: "sc" }, h.score.toFixed(3)))));
}

function renderAnswer(d) {
  const out = $("#answer");
  if (d.alert) {
    out.before(el("p", { class: "alarm", role: "alert", id: "alarm" }, el("b", {}, "Señal de alarma. "), d.alert));
  }
  if (!d.grounded) {
    const step = d.trace[d.trace.length - 1];
    out.replaceChildren(el("div", { class: "none" },
      el("h3", {}, "Sin evidencia en las guías"),
      el("p", {}, "No hay pasajes indexados que respondan esta pregunta con suficiente confianza. Por diseño, el sistema no responde sin respaldo."),
      gauge(step), el("p", { class: "meta" }, `${d.trace.length} intento(s) · ${d.ms} ms`)));
    return;
  }
  out.replaceChildren(...d.citations.map((c, i) => {
    const btn = el("button", { type: "button", class: "cite", "aria-pressed": "false",
      onclick: () => openCitation(c) }, el("b", {}, String(i + 1)), `${c.source}, p. ${c.page}`);
    btn.dataset.id = c.id;
    return el("div", { class: "pass" }, passage(c), btn);
  }), el("p", { class: "meta" }, `${d.trace.length} intento(s) · ${d.ms} ms · modo ${state.mode}${$("#rerank").checked ? " + reranker" : ""}`));
}

// Pasaje a oraciones completas. Por defecto: la oración clave con contexto; "Ver pasaje completo" lo despliega.
function passage(c) {
  const t = c.snippet || c.text, i = c.key ? t.indexOf(c.key) : -1;
  const full = (tag) => {
    if (i < 0) return el(tag, {}, t);
    return el(tag, {}, t.slice(0, i), el("mark", {}, c.key), t.slice(i + c.key.length));
  };
  if (i < 0 || t.length <= 420) return full("p");
  let end = Math.min(t.length, i + Math.max(c.key.length + 220, 420));
  if (end < t.length) end = Math.max(i + c.key.length, t.lastIndexOf(" ", end));   // no cortar palabras
  const short = el("p", {}, i > 0 ? "… " : "", el("mark", {}, c.key), t.slice(i + c.key.length, end), end < t.length ? " …" : "");
  const long = full("p"); long.hidden = true;
  const more = el("button", { type: "button", class: "more", "aria-expanded": "false" }, "Ver pasaje completo");
  more.addEventListener("click", () => {
    const open = long.hidden;
    long.hidden = !open; short.hidden = open;
    more.setAttribute("aria-expanded", String(open));
    more.textContent = open ? "Ver menos" : "Ver pasaje completo";
  });
  return el("div", { class: "psg" }, short, long, more);
}

function gauge(step) {
  if (step.best_score == null) return el("span");
  const lo = -12, hi = 8, pos = (v) => `${Math.min(100, Math.max(0, ((v - lo) / (hi - lo)) * 100))}%`;
  const g = el("div", { class: "gauge", role: "img", "aria-label": `Mejor score ${step.best_score.toFixed(1)}, umbral ${step.min_score}` });
  const tick = el("div", { class: "tick" }), dot = el("div", { class: "dot" });
  tick.style.left = pos(step.min_score); dot.style.left = pos(step.best_score);
  const l1 = el("span", { class: "lbl" }, `umbral ${step.min_score}`), l2 = el("span", { class: "lbl" }, step.best_score.toFixed(1));
  l1.style.left = pos(step.min_score); l2.style.left = pos(step.best_score);
  l2.style.top = "1.7rem";
  g.append(el("div", { class: "track" }), tick, dot, l1, l2);
  g.style.marginBottom = "1.2rem";
  return g;
}

/* ---------- visor ---------- */
async function openCitation(c) {
  document.querySelectorAll(".cite").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.id === c.id)));
  $("#vmeta").textContent = `${c.source} · p. ${c.page}`;
  const page = $("#page");
  $("#vempty").hidden = true;
  page.hidden = false;
  page.replaceChildren(el("p", {}, "Cargando página…"));
  try {
    const q = new URLSearchParams({ source: c.source, page: c.page, chunk_id: c.id });
    const r = await fetch(`/page?${q}`);
    if (!r.ok) throw new Error();
    const p = await r.json();
    if (p.start == null) {
      page.replaceChildren(el("p", {}, p.text));
    } else {
      const mark = el("mark", {}, p.text.slice(p.start, p.end));
      page.replaceChildren(el("p", {}, p.text.slice(0, p.start), mark, p.text.slice(p.end)));
      mark.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  } catch {
    // La página no se pudo cargar: se muestra el pasaje recuperado.
    page.replaceChildren(el("p", {}, c.text));
  }
}

/* ---------- evaluación ---------- */
$("#evalbtn").addEventListener("click", async () => {
  const box = $("#evalbox");
  box.replaceChildren(el("p", {}, "Cargando…"));
  box.showModal();
  try {
    const d = await (await fetch("/static/eval.json")).json();
    const bar = (cls, label, v) => el("div", { class: `bar ${cls}` }, el("span", {}, label),
      el("i", { style: `width:${Math.round(v * 100)}%` }), el("span", {}, v.toFixed(2)));
    box.replaceChildren(
      el("button", { class: "x", type: "button", onclick: () => box.close() }, "Cerrar"),
      el("h2", { id: "evtitle" }, "Evaluación del sistema"),
      el("p", { class: "meta" }, `${d.corpus} · ${d.set}`),
      el("div", { class: "bars" }, ...d.variants.map((v) => el("div", {}, el("div", { class: "v" }, v.name),
        bar("", "recall@5", v.recall), bar("mrr", "MRR", v.mrr), bar("e2e", "e2e", v.e2e),
        v.abst_ok == null ? el("span") : el("p", { class: "meta" },
          `abstención correcta ${Math.round(v.abst_ok * 100)}% · falsa ${Math.round(v.abst_false * 100)}% · ${v.sec} s/pregunta`)))),
      el("ul", {}, ...d.caveats.map((c) => el("li", {}, c))));
  } catch { box.replaceChildren(el("p", {}, "No se pudo cargar la evaluación.")); }
});
