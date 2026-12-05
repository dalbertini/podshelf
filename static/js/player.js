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
    if (push) history.pushState({}, "", url);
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
function initPage() {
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
