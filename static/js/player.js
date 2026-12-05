/* Podshelf - lecteur persistant */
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

let currentEp = null;
let saveTimer = null;
let podcastTitles = {}; // rempli à la lecture si besoin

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

/* Marquer lu / non lu */
function markEpisode(epId, status) {
  fetch("/api/mark", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: epId, status }),
  }).then(() => {
    const dots = document.querySelectorAll(`.status-dot`);
    // rafraîchit simplement la page fiche
    const sel = document.getElementById("mark-select");
    if (sel) sel.dataset.saved = status;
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

/* Bascule grille / liste (page podcasts) */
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
