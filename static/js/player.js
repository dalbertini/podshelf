/* Podshelf - lecteur persistant + navigation sans rechargement (pjax) */
const audio = document.getElementById("audio");
const player = document.getElementById("player");
const elCover = document.getElementById("pl-cover");
const elTitle = document.getElementById("pl-title");
const elPodcast = document.getElementById("pl-podcast");
const elPlay = document.getElementById("pl-play");
const elBar = document.getElementById("pl-bar");
const elCur = document.getElementById("pl-cur");
const elDur = document.getElementById("pl-dur");
const elSpeed = document.getElementById("pl-speed");
const main = document.querySelector("main");

let currentEp = null;
let saveTimer = null;

function fmt(s) {
  s = Math.max(0, Math.floor(s || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`
           : `${m}:${String(sec).padStart(2, "0")}`;
}

async function playEpisode(epId) {
  const res = await fetch(`/episode-data/${epId}`);
  const ep = await res.json();
  currentEp = epId;
  player.hidden = false;
  elCover.src = ep.image || "";
  elTitle.textContent = ep.title;
  elPodcast.textContent = ep.podcast_title;
  audio.src = `/audio/${epId}`;
  if (ep.position > 30 && ep.position < (ep.duration || Infinity) - 5) {
    audio.currentTime = ep.position;
  }
  audio.playbackRate = parseFloat(elSpeed.value);
  audio.play();
  elPlay.textContent = "⏸";
}

function saveProgress() {
  if (!currentEp || !audio.duration) return;
  fetch("/api/progress", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      id: currentEp,
      position: audio.currentTime,
      duration: audio.duration,
    }),
  });
}

elPlay.addEventListener("click", () => {
  if (audio.paused) { audio.play(); elPlay.textContent = "⏸"; }
  else { audio.pause(); elPlay.textContent = "▶"; saveProgress(); }
});
document.getElementById("pl-back").addEventListener("click", () => audio.currentTime -= 30);
document.getElementById("pl-fwd").addEventListener("click", () => audio.currentTime += 30);
document.getElementById("pl-prev").addEventListener("click", () => skipTo("prev"));
document.getElementById("pl-next").addEventListener("click", () => skipTo("next"));

async function skipTo(dir) {
  if (!currentEp) return;
  // "Suivant" : la file d'ecoute a la priorite (meme comportement que l'enchainement auto)
  if (dir === "next") {
    try {
      const res = await (await fetch("/api/queue/consume", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: currentEp }),
      })).json();
      if (res.next_id) { playEpisode(res.next_id); return; }
    } catch {}
  }
  // sinon : voisin du meme podcast (precedent / suivant par date)
  try {
    const res = await (await fetch(`/api/neighbor/${currentEp}/${dir}`)).json();
    if (res.ok && res.id) playEpisode(res.id);
  } catch {}
}

document.getElementById("pl-close").addEventListener("click", () => {
  saveProgress(); audio.pause(); player.hidden = true;
});
elSpeed.addEventListener("change", () => audio.playbackRate = parseFloat(elSpeed.value));

elBar.addEventListener("input", () => {
  if (audio.duration) audio.currentTime = elBar.value / 1000 * audio.duration;
});

audio.addEventListener("timeupdate", () => {
  if (!audio.duration) return;
  elBar.value = audio.currentTime / audio.duration * 1000;
  elCur.textContent = fmt(audio.currentTime);
  elDur.textContent = fmt(audio.duration);
  if (!saveTimer) saveTimer = setInterval(saveProgress, 10000);
});
audio.addEventListener("ended", () => {
  saveProgress(); elPlay.textContent = "▶";
  // enchainement automatique de la file d'ecoute
  if (!currentEp) return;
  fetch("/api/queue/consume", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: currentEp }),
  }).then(r => r.json()).then(res => {
    if (res.next_id) playEpisode(res.next_id);
  }).catch(() => {});
});
window.addEventListener("beforeunload", saveProgress);

/* Marquer lu / non lu (delegue : marche apres chaque navigation) */
function markEpisode(epId, status) {
  fetch("/api/mark", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: epId, status }),
  });
}

/* Notes */
function saveNotes(epId) {
  const notes = document.getElementById("notes").value;
  fetch(`/api/notes/${epId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ notes }),
  }).then(() => {
    const ok = document.getElementById("notes-ok");
    ok.hidden = false;
    setTimeout(() => (ok.hidden = true), 2000);
  });
}

/* ------------------------------------------------------------------ */
/* File d'ecoute (fonctions globales appelees inline par les boutons).  */
/* ------------------------------------------------------------------ */
function addToQueue(epId, btn) {
  const old = btn.textContent;
  btn.disabled = true; btn.textContent = "…";
  fetch("/api/queue/add", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: epId }),
  }).then(r => r.json()).then(res => {
    btn.textContent = res.already ? "✔ (déjà)" : "✓";
    const c = document.getElementById("queue-count");
    if (c && !res.already) {
      c.textContent = parseInt(c.textContent || "0", 10) + 1;
      c.hidden = false;
    }
    setTimeout(() => { btn.textContent = old; btn.disabled = false; }, 1200);
  }).catch(() => { btn.textContent = old; btn.disabled = false; });
}

function queueRemove(epId) {
  fetch("/api/queue/remove", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: epId }),
  }).then(() => {
    const c = document.getElementById("queue-count");
    if (c) {
      const n = Math.max(0, parseInt(c.textContent || "0", 10) - 1);
      c.textContent = n; c.hidden = n === 0;
    }
    navigate(location.pathname);
  });
}

function queueMove(epId, dir) {
  fetch("/api/queue/move", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: epId, dir: dir }),
  }).then(() => navigate(location.pathname));
}

/* ------------------------------------------------------------------ */
/* Navigation sans rechargement : le lecteur ne s'arrete jamais.       */
/* ------------------------------------------------------------------ */
function sameOrigin(url) {
  return new URL(url, location.href).origin === location.origin;
}

async function navigate(url, push = true) {
  try {
    const res = await fetch(url, { headers: { "X-Pjax": "1" } });
    if (!res.ok) { location.href = url; return; }
    const doc = new DOMParser().parseFromString(await res.text(), "text/html");
    const newMain = doc.querySelector("main");
    if (!newMain) { location.href = url; return; }
    main.innerHTML = newMain.innerHTML;
    document.title = doc.title;
    // met a jour l'etat actif de la barre laterale
    document.querySelectorAll(".sidebar nav a").forEach(a => {
      const match = doc.querySelector(`.sidebar nav a[href="${a.getAttribute("href")}"]`);
      if (match) a.className = match.className;
    });
    if (push) history.pushState({}, "", res.url);  // URL reelle (suit les redirections)
    window.scrollTo({ top: 0 });
    initPage();
  } catch {
    location.href = url;  // secours : navigation classique
  }
}

document.addEventListener("click", (e) => {
  const a = e.target.closest("a");
  if (!a) return;
  const href = a.getAttribute("href");
  if (!href || a.target === "_blank" || href.startsWith("#")
      || href.startsWith("http") && !sameOrigin(href)
      || href.startsWith("javascript:")
      || a.hasAttribute("download")) return;
  e.preventDefault();
  navigate(href);
});

window.addEventListener("popstate", () => navigate(location.pathname + location.search, false));

/* ------------------------------------------------------------------ */
/* Minuteur de sommeil (lecteur).                                       */
/* ------------------------------------------------------------------ */
let sleepEnd = 0;
let sleepTimer = null;

function sleepLabel() {
  const btn = document.getElementById("pl-sleep");
  if (!btn) return;
  if (!sleepEnd) { btn.textContent = "🌙"; btn.title = "Minuteur de sommeil"; return; }
  const min = Math.max(1, Math.ceil((sleepEnd - Date.now()) / 60000));
  btn.textContent = "🌙 " + min;
  btn.title = "Lecture coupée dans environ " + min + " min (clic pour annuler)";
}

function cancelSleep() {
  clearInterval(sleepTimer);
  sleepTimer = null;
  sleepEnd = 0;
  sleepLabel();
}

function tickSleep() {
  if (!sleepEnd) return;
  if (Date.now() >= sleepEnd) {
    const a = document.getElementById("audio");
    if (a) { try { a.pause(); } catch {} }
    cancelSleep();
    const btn = document.getElementById("pl-sleep");
    if (btn) { btn.textContent = "😴"; setTimeout(sleepLabel, 3000); }
    return;
  }
  sleepLabel();
}

function startSleep(min) {
  cancelSleep();
  sleepEnd = Date.now() + min * 60000;
  sleepTimer = setInterval(tickSleep, 5000);
  tickSleep();
}

document.addEventListener("click", (e) => {
  // ouvrir / fermer le menu du minuteur
  const btn = e.target.closest("#pl-sleep");
  if (btn) {
    const menu = document.getElementById("sleep-menu");
    if (menu) {
      if (sleepEnd) { cancelSleep(); menu.hidden = true; return; }  // clic = annuler
      menu.hidden = !menu.hidden;
    }
    return;
  }
  if (!e.target.closest("#sleep-menu")) {
    const menu = document.getElementById("sleep-menu");
    if (menu) menu.hidden = true;
    return;
  }
  const opt = e.target.closest("#sleep-menu button");
  if (opt) {
    const min = parseInt(opt.getAttribute("data-min"), 10);
    document.getElementById("sleep-menu").hidden = true;
    if (min) startSleep(min); else cancelSleep();
  }
});

/* ------------------------------------------------------------------ */
/* Telechargement hors ligne en masse (page Podcasts, admin).          */
/* ------------------------------------------------------------------ */
let bulkPollTimer = null;

function bulkCheckedIds() {
  return [...document.querySelectorAll(".bulk-check-input:checked")]
    .map(c => c.getAttribute("data-ep"));
}

function updateBulkSelection() {
  const bar = document.getElementById("bulk-bar");
  if (!bar) return;
  const boxes = [...document.querySelectorAll(".bulk-check-input:not(:disabled)")];
  const ids = bulkCheckedIds();
  const go = document.getElementById("bulk-go");
  const count = document.getElementById("bulk-count");
  if (!bar.dataset.busy) {
    bar.hidden = ids.length === 0;   // la barre ET son bouton apparaissent des la 1re case
    if (go) go.hidden = false;
    if (count) count.textContent = ids.length;
  }
  const all = document.getElementById("bulk-select-all");
  if (all) all.checked = boxes.length > 0 && ids.length === boxes.length;
}

function showBulkProgress(st) {
  const bar = document.getElementById("bulk-bar");
  if (!bar) return;
  bar.dataset.busy = "1";
  bar.hidden = false;
  const txt = document.getElementById("bulk-text");
  const go = document.getElementById("bulk-go");
  if (go) go.hidden = true;
  if (st.running) {
    txt.textContent = `⬇ ${st.current || "…"} — ${st.done_eps}/${st.total_eps} épisodes`
      + (st.errors ? ` (${st.errors} échecs)` : "");
  } else {
    txt.textContent = `✓ Terminé : ${st.done_eps} épisode(s) téléchargés`
      + (st.errors ? `, ${st.errors} échecs` : "");
  }
}

function pollBulkStatus() {
  clearInterval(bulkPollTimer);
  bulkPollTimer = setInterval(async () => {
    const bar = document.getElementById("bulk-bar");
    if (!bar) { clearInterval(bulkPollTimer); return; }  // page quittee
    let st;
    try {
      st = await (await fetch("/api/bulk-status")).json();
    } catch { return; }
    showBulkProgress(st);
    if (!st.running) {
      clearInterval(bulkPollTimer);
      bulkPollTimer = null;
      delete bar.dataset.busy;
      setTimeout(() => {
        const b = document.getElementById("bulk-bar");
        if (b) { b.hidden = true; navigate(location.pathname); }  // rafraichit les badges
      }, 2500);
    }
  }, 1000);
}

document.addEventListener("click", (e) => {
  // (les cases portent un stopPropagation inline : le clic n'atteint jamais la ligne)
  // bouton flottant : lance le telechargement en masse
  const go = e.target.closest("#bulk-go");
  if (go) {
    go.disabled = true;
    fetch("/api/bulk-download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ episode_ids: bulkCheckedIds() }),
    }).then(r => r.json()).then(res => {
      go.disabled = false;
      if (res.ok) { pollBulkStatus(); }
      else { alert(res.error || "Echec du lancement."); updateBulkSelection(); }
    }).catch(() => { go.disabled = false; });
  }
});

document.addEventListener("change", (e) => {
  if (e.target.classList && e.target.classList.contains("bulk-check-input"))
    updateBulkSelection();
  if (e.target.id === "bulk-select-all") {
    document.querySelectorAll(".bulk-check-input:not(:disabled)").forEach(c => {
      c.checked = e.target.checked;
    });
    updateBulkSelection();
  }
});

/* Les formulaires GET (recherche) passent aussi par la navigation douce */
document.addEventListener("submit", (e) => {
  const form = e.target;
  if (form.method && form.method.toLowerCase() !== "get") return;
  if (!sameOrigin(form.action || location.href)) return;
  e.preventDefault();
  const data = new FormData(form);
  const params = new URLSearchParams();
  for (const [k, v] of data) if (v) params.append(k, v);
  navigate((form.getAttribute("action") || location.pathname) + "?" + params.toString());
});

/* Liaisons propres a la page courante (re-executees apres chaque navigation) */
async function initPage() {
  const bar = document.getElementById("bulk-bar");
  if (bar && bar.dataset.admin === "1") {
    try {
      const st = await (await fetch("/api/bulk-status")).json();
      if (st.running) { showBulkProgress(st); pollBulkStatus(); }
    } catch {}
  }
  const gridBtn = document.getElementById("view-grid");
  const listBtn = document.getElementById("view-list");
  if (gridBtn && listBtn) {
    const wrap = document.getElementById("pod-grid");
    listBtn.addEventListener("click", () => {
      wrap.style.display = "flex";
      wrap.style.flexDirection = "column";
      gridBtn.classList.remove("active"); listBtn.classList.add("active");
    });
    gridBtn.addEventListener("click", () => {
      wrap.style.display = ""; wrap.style.flexDirection = "";
      listBtn.classList.remove("active"); gridBtn.classList.add("active");
    });
  }
}
initPage();
