"use strict";

const by = id => document.getElementById(id);
const rows = JSON.parse(by("recordings").textContent).songs;
const song = rows.find(row => row.case_id === location.hash.slice(1)) || rows[0];
const roles = {A: new Audio(), B: new Audio()};
const sources = createRecordingSources();
const trials = [];
const total = 10;
let assignment, current = "X", heard = false, playing = false, starting = false, attempt = 0;
let ready = false, position = 0;
let shared = null;
const shortTime = seconds => Math.floor(seconds / 60) + ":" + String(Math.floor(seconds % 60)).padStart(2, "0");

by("back").href = "index.html#" + song.case_id;
by("name").textContent = song.song + " · " + song.artist;
by("excerpt").textContent = shortTime(song.cue_s) + "–" + shortTime(song.cue_s + song.excerpt_s) + " in the release.";

function choose(side) {
  current = side;
  const audible = side === "X" ? assignment : side;
  for (const [name, audio] of Object.entries(roles)) audio.muted = name !== audible;
  if (shared) {
    const now = shared.context.currentTime;
    for (const [name, gain] of Object.entries(shared.gains)) {
      gain.gain.cancelAndHoldAtTime(now);
      gain.gain.linearRampToValueAtTime(name === audible ? 1 : 0, now + .008);
    }
  }
  document.querySelectorAll("[data-side]").forEach(button =>
    button.setAttribute("aria-pressed", String(button.dataset.side === current)));
  if (playing && side === "X") enableAnswer();
}

function enableAnswer() {
  heard = true;
  by("answer-a").disabled = by("answer-b").disabled = false;
}

function pause() {
  ++attempt;
  starting = false;
  for (const audio of Object.values(roles)) audio.pause();
  if (playing) position = shared ? Math.min(song.excerpt_s, shared.offset + Math.max(0, shared.context.currentTime - shared.start)) : roles.A.currentTime;
  if (shared) {
    for (const src of shared.sources) {
      src.onended = null;
      try { src.stop(); } catch {}
      src.disconnect();
    }
    shared.sources = [];
  }
  playing = false;
  by("play").textContent = "Play";
}

function displayTime() {
  by("position").textContent = shortTime(position) + " / " + shortTime(song.excerpt_s);
}

async function play() {
  if (!ready || starting || playing) return;
  if (position >= song.excerpt_s - .08) position = 0;
  const token = ++attempt;
  starting = true;
  try {
    if (shared) {
      await shared.context.resume();
      if (token !== attempt) return;
      shared.offset = position;
      shared.start = shared.context.currentTime + .025;
      for (const name of ["A", "B"]) {
        const src = shared.context.createBufferSource();
        src.buffer = shared.buffers[name];
        src.connect(shared.gains[name]);
        shared.sources.push(src);
        src.start(shared.start, position);
      }
      shared.sources[0].onended = endPlayback;
    } else {
      for (const audio of Object.values(roles)) audio.currentTime = position;
      await Promise.all(Object.values(roles).map(audio => audio.play()));
    }
    if (token !== attempt) return;
    starting = false;
    playing = true;
    by("play").textContent = "Pause";
    if (current === "X") enableAnswer();
  } catch {
    if (token !== attempt) return;
    pause();
    by("status").textContent = "Playback paused. Press Play to retry this trial.";
  }
}

function beginTrial() {
  pause();
  position = 0;
  assignment = crypto.getRandomValues(new Uint8Array(1))[0] < 128 ? "A" : "B";
  heard = false;
  by("answer-a").disabled = by("answer-b").disabled = true;
  by("status").textContent = "Trial " + (trials.length + 1) + " of " + total;
  choose("X");
  displayTime();
}

function finish() {
  ready = false;
  by("question").hidden = true;
  by("result").hidden = false;
  document.querySelectorAll("[data-control]").forEach(b => b.disabled = true);
  const hits = trials.filter(t => t.expected === t.answer).length;
  let coefficient = 1, tail = 0;
  for (let k = 0; k <= total; k++) {
    if (k >= hits) tail += coefficient / (2 ** total);
    coefficient = coefficient * (total - k) / (k + 1);
  }
  by("status").textContent = "Test complete";
  by("score").textContent = hits + " of " + total + " correct. The chance of this many correct answers or more by independent guessing is " + (tail * 100).toFixed(1) + "% for this run on this passage.";
  const response = {schema: "drill-bench-abx-1", case_id: song.case_id, song: song.song, cue_s: song.cue_s,
                    excerpt_s: song.excerpt_s, correct: hits, trials, one_sided_chance_probability: tail,
                    transport: shared ? "shared sample clock" : "native media"};
  const url = URL.createObjectURL(new Blob([JSON.stringify(response, null, 2)], {type: "application/json"}));
  by("export").href = url;
  window.addEventListener("pagehide", () => URL.revokeObjectURL(url), {once: true});
}

function answer(which) {
  if (!ready || !heard) return;
  pause();
  trials.push({trial: trials.length + 1, answer: which, expected: assignment});
  if (trials.length === total) finish();
  else beginTrial();
}

document.querySelectorAll("[data-side]").forEach(button => button.onclick = () => choose(button.dataset.side));
by("answer-a").onclick = () => answer("A");
by("answer-b").onclick = () => answer("B");
by("play").onclick = () => playing || starting ? pause() : play();
by("restart").onclick = () => {
  const resume = playing || starting;
  pause();
  position = 0;
  displayTime();
  if (resume) play();
};
roles.A.ontimeupdate = () => {
  if (playing) {
    position = roles.A.currentTime;
    displayTime();
  }
};
function endPlayback() {
  if (playing) {
    pause();
    position = song.excerpt_s;
    displayTime();
  }
}
for (const audio of Object.values(roles)) audio.onended = endPlayback;
setInterval(() => {
  if (shared && playing) {
    position = Math.min(song.excerpt_s, shared.offset + Math.max(0, shared.context.currentTime - shared.start));
    displayTime();
  }
}, 200);

async function loadSide(label, version) {
  const audio = roles[label];
  audio.preload = "auto";
  const path = "audio/" + song.case_id + "/excerpt/" + version + ".mp3";
  const url = await sources.load(path);
  await new Promise((resolve, reject) => {
    audio.oncanplay = resolve;
    audio.onerror = reject;
    audio.src = url;
    audio.load();
  });
}

async function preparePair() {
  const Context = window.AudioContext || window.webkitAudioContext;
  if (Context && location.protocol !== "file:") {
    let context;
    try {
      context = new Context();
      const gains = {}, buffers = {};
      await Promise.all([["A", "target"], ["B", "reconstruction"]].map(async ([name, role]) => {
        const url = await sources.load("audio/" + song.case_id + "/excerpt/" + role + ".mp3");
        const response = await fetch(url);
        if (!response.ok) throw new Error("Audio transfer failed");
        buffers[name] = await context.decodeAudioData(await response.arrayBuffer());
        gains[name] = context.createGain();
        if (!gains[name].gain.cancelAndHoldAtTime) throw new Error("Unsupported gain automation");
        gains[name].connect(context.destination);
      }));
      shared = {context, gains, buffers, sources: [], start: 0, offset: 0};
      return;
    } catch {
      if (context) await context.close().catch(() => {});
    }
  }
  await Promise.all([loadSide("A", "target"), loadSide("B", "reconstruction")]);
}

preparePair()
  .then(() => {
    ready = true;
    document.querySelectorAll("[data-control]").forEach(b => b.disabled = false);
    beginTrial();
  }).catch(() => { by("status").textContent = "Could not load this passage. Reopen the listening room and try again."; });
