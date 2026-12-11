"use strict";

const token = document.querySelector('meta[name="token"]').content;
const $ = (id) => document.getElementById(id);
const LABELS = { pending: "na fila", running: "convertendo", done: "pronto",
  skipped: "já existe", error: "erro", cancelled: "cancelado" };
const rows = new Map();
let running = false;

async function api(path, body) {
  const response = await fetch(`/api/${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "X-Token": token, "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || response.statusText);
  return data;
}

const native = () => window.pywebview && window.pywebview.api;
const preset = () => document.querySelector('input[name="preset"]:checked').value;

// Preferências ficam salvas entre execuções.
const prefs = JSON.parse(localStorage.getItem("prefs") || "{}");
if (prefs.dest) $("dest").value = prefs.dest;
if (prefs.workers) $("workers").value = prefs.workers;
$("safeNames").checked = !!prefs.safeNames;
const saved = document.querySelector(`input[name="preset"][value="${CSS.escape(prefs.preset || "")}"]`);
if (saved) saved.checked = true;
document.documentElement.dataset.theme = prefs.theme || "dark";

function savePrefs() {
  localStorage.setItem("prefs", JSON.stringify({
    dest: $("dest").value, workers: $("workers").value, safeNames: $("safeNames").checked,
    preset: preset(), theme: document.documentElement.dataset.theme,
  }));
}

function createRow(job) {
  const li = document.createElement("li");
  li.innerHTML = '<div class="name"><div></div><small></small></div>' +
    '<span class="badge"></span><button class="remove" title="Remover">✕</button>' +
    '<div class="bar"><i></i></div>';
  li.querySelector("button").onclick = () => api("remove", { id: job.id }).then(refresh);
  $("list").append(li);
  return li;
}

function render({ jobs, running: isRunning }) {
  running = isRunning;
  const alive = new Set(jobs.map((j) => j.id));
  for (const [id, li] of rows) if (!alive.has(id)) { li.remove(); rows.delete(id); }

  for (const job of jobs) {
    if (!rows.has(job.id)) rows.set(job.id, createRow(job));
    const li = rows.get(job.id);
    const file = job.src.split(/[\\/]/).pop();
    const info = li.querySelector("small");
    li.className = job.status;
    li.title = job.out || job.src;
    li.querySelector(".name div").textContent = file;
    info.className = job.error ? "err" : "";
    info.textContent = job.error || `${(job.size / 1048576).toFixed(1)} MB` +
      (job.rel_dir ? ` · ${job.rel_dir}` : "");
    li.querySelector(".badge").textContent = job.status === "running"
      ? `${Math.round(job.progress * 100)}%` : LABELS[job.status];
    li.querySelector("button").disabled = job.status === "running";
    li.querySelector("i").style.width = `${job.progress * 100}%`;
  }

  const count = (s) => jobs.filter((j) => j.status === s).length;
  const total = jobs.length;
  const progress = total ? jobs.reduce((sum, j) => sum + j.progress, 0) / total : 0;
  $("empty").hidden = total > 0;
  $("count").textContent = total ? `${total} vídeo(s)` : "";
  $("totalBar").style.width = `${progress * 100}%`;
  $("start").textContent = running ? "Cancelar" : "Converter";
  $("start").disabled = !total;
  $("clear").disabled = running || !total;

  const finished = count("done") + count("skipped") + count("error") + count("cancelled");
  if (!total) $("status").textContent = "Adicione vídeos para começar.";
  else if (running) $("status").textContent = `Convertendo… ${finished} de ${total}`;
  else if (finished) {
    $("status").textContent = `${count("done")} convertido(s)` +
      (count("skipped") ? ` · ${count("skipped")} já existia(m)` : "") +
      (count("error") ? ` · ${count("error")} com erro` : "") +
      (count("cancelled") ? ` · ${count("cancelled")} cancelado(s)` : "");
  } else $("status").textContent = "Pronto para converter.";
}

const refresh = () => api("state").then(render);

async function poll() {
  try { await refresh(); } catch (e) { $("status").textContent = "Sem conexão com o conversor."; }
  setTimeout(poll, running ? 500 : 1000);
}

async function add(method, question) {
  if (native()) await native()[method]();
  else {
    // Sem janela nativa (modo navegador): informa o caminho manualmente.
    const path = prompt(question);
    if (path) await api("add", { paths: [path] });
  }
  refresh();
}

$("addFiles").onclick = () => add("pick_files", "Caminho completo do arquivo de vídeo:");
$("addFolder").onclick = () => add("pick_folder", "Caminho completo da pasta:");
$("clear").onclick = () => api("clear", {}).then(refresh);
$("pickDest").onclick = async () => {
  const chosen = native() ? await native().pick_dest() : prompt("Pasta de destino:", $("dest").value);
  if (chosen) { $("dest").value = chosen; savePrefs(); }
};
$("open").onclick = async () => {
  if (!native() || !(await native().open_folder($("dest").value))) {
    $("status").textContent = `Os arquivos ficam em: ${$("dest").value}`;
  }
};
$("start").onclick = async () => {
  savePrefs();
  try {
    if (running) await api("cancel", {});
    else await api("start", {
      preset: preset(), dest: $("dest").value.trim(), safe_names: $("safeNames").checked,
      skip_existing: $("skip").checked, workers: Number($("workers").value) || 1,
    });
    await refresh();
  } catch (e) { $("status").textContent = e.message; }
};
$("theme").onclick = () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === "light" ? "dark" : "light";
  savePrefs();
};
document.querySelector("aside").addEventListener("change", savePrefs);

// Impede que soltar um arquivo navegue para fora do app.
for (const type of ["dragover", "drop"]) document.addEventListener(type, (e) => e.preventDefault());

poll();
