// app.js - the frontend: upload, follow the job, play the result (P2 exercise 6).
// nginx sends /api/... to the API, so every request goes to the same address as the page.

const API = "/api";
const $ = id => document.getElementById(id);
const CODEC_NAMES = { vp8: "VP8", vp9: "VP9", h265: "H.265", av1: "AV1", ladder: "Ladder" };
// MIME type with codec, to ask the browser before playing: Chrome and Firefox
// usually cannot play H.265
const PLAYABLE = {
  vp8: 'video/webm; codecs="vp8"', vp9: 'video/webm; codecs="vp9"',
  h265: 'video/mp4; codecs="hvc1.1.6.L120.90"', av1: 'video/mp4; codecs="av01.0.08M.08"',
};
let timer = null;

function mode() {
  return document.querySelector('input[name="mode"]:checked').value;
}

function megabytes(bytes) {
  return `${(bytes / 1e6).toFixed(1)} MB`;
}

function clock(seconds) {
  const s = Math.floor(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function show(screen) {
  for (const id of ["setup", "fight", "result"]) $(id).hidden = id !== screen;
}

function setBar(percent, phase) {
  $("bar-fill").style.width = `${percent}%`;
  $("bar").setAttribute("aria-valuenow", Math.round(percent));
  $("percent").textContent = `${Math.round(percent)}%`;
  if (phase) $("phase").textContent = phase;
}

function errorText(status, body) {
  // FastAPI answers {"detail": "text"}, or a list of problems for invalid fields (422)
  const detail = body && body.detail;
  if (Array.isArray(detail)) return detail.map(item => item.msg).join(", ");
  return detail || `The server answered ${status}`;
}

// --- 1. Setup ---------------------------------------------------------------

$("file").addEventListener("change", () => {
  const file = $("file").files[0];
  $("file-name").textContent = file ? `${file.name} · ${megabytes(file.size)}` :
    "Drop a video here or click to choose one";
  $("drop").classList.toggle("ready", Boolean(file));
});

for (const radio of document.querySelectorAll('input[name="mode"]')) {
  radio.addEventListener("change", () => {
    const ladder = mode() === "ladder";
    $("bitrate-box").hidden = ladder;
    $("ladder-info").hidden = !ladder;
  });
}

$("bitrate").addEventListener("input", () => {
  $("bitrate-value").textContent = `${$("bitrate").value} kb/s`;
});

$("setup").addEventListener("submit", event => {
  event.preventDefault();
  const file = $("file").files[0];
  if (!file) {
    $("setup-error").textContent = "Insert a video first";
    return;
  }
  $("setup-error").textContent = "";
  start(file, mode());
});

// --- 2. Upload and follow the job -------------------------------------------

function start(file, chosen) {
  const form = new FormData();
  form.append("file", file);
  let url;
  if (chosen === "ladder") {
    url = `${API}/video/ladder`;
    form.append("hls", "true");
  } else {
    url = `${API}/video/convert`;
    form.append("codec", chosen);
    form.append("bitrate_kbps", $("bitrate").value);
  }

  $("fight-title").textContent = `${CODEC_NAMES[chosen]}: fight!`;
  setBar(0, "Uploading");
  show("fight");
  const began = Date.now();
  timer = setInterval(() => { $("clock").textContent = clock((Date.now() - began) / 1000); }, 250);

  // XMLHttpRequest and not fetch: fetch cannot report the progress of an upload
  const request = new XMLHttpRequest();
  request.open("POST", url);
  request.responseType = "json";
  request.upload.onprogress = event => {
    if (event.lengthComputable) setBar(100 * event.loaded / event.total, "Uploading");
  };
  request.onload = () => {
    if (request.status === 202) follow(request.response.id, chosen);
    else fail(errorText(request.status, request.response));
  };
  request.onerror = () => fail("Cannot reach the API. Is it running?");
  request.send(form);
}

async function follow(id, chosen) {
  setBar(0, "Waiting for the encoder");
  while (true) {
    let job;
    try {
      const response = await fetch(`${API}/jobs/${id}`);
      job = await response.json();
      if (!response.ok) return fail(errorText(response.status, job));
    } catch (error) {
      return fail("Lost the connection with the API");
    }
    if (job.status === "done") return finish(job, chosen);
    if (job.status === "error") return fail(job.error);
    // The step says which part it is in, like "720p (2/4): encoding"
    if (job.status === "running") setBar(job.progress, job.step || "Encoding");
    await new Promise(resolve => setTimeout(resolve, 500));
  }
}

// --- 3. Result ----------------------------------------------------------------

async function finish(job, chosen) {
  clearInterval(timer);
  $("result-title").textContent = "You win!";
  $("result").classList.remove("lost");
  const video = $("video");
  video.hidden = true;
  $("player").hidden = true;
  $("renditions").hidden = true;
  $("play-error").textContent = "";

  if (chosen === "ladder") {
    const report = await (await fetch(API + job.result_url)).json();
    const rows = report.renditions.map(r => `<tr><td>${r.name}</td><td>${megabytes(r.size_bytes)}</td>
      <td>${r.real_kbps ?? "-"} kb/s</td><td><a href="${API}/jobs/${job.id}/files/${r.file}"
      download>${r.file}</a></td></tr>`);
    $("renditions").tBodies[0].innerHTML = rows.join("");
    $("renditions").hidden = false;
    $("result-summary").textContent =
      `${report.renditions.length} renditions in ${job.seconds} s, cut into HLS segments of 2 s.`;
    // The player of exercise 5, inside the page. The stream goes through nginx too
    $("player").src = `${API}/player?embed=1&src=${encodeURIComponent(API + job.stream_url)}`;
    $("player").hidden = false;
    $("download").href = API + job.result_url;
    $("download").textContent = "Download the list (JSON)";
  } else {
    $("result-summary").textContent =
      `${CODEC_NAMES[chosen]} at ${$("bitrate").value} kb/s: ${megabytes(job.size_bytes)} ` +
      `in ${job.seconds} s.`;
    video.src = API + job.result_url;
    video.hidden = false;
    if (!video.canPlayType(PLAYABLE[chosen])) {
      $("play-error").textContent =
        `This browser cannot play ${CODEC_NAMES[chosen]}. Download it and open it with VLC, ` +
        "or try Safari or Edge.";
    }
    $("download").href = API + job.result_url;
    $("download").textContent = "Download the video";
  }
  show("result");
}

function fail(message) {
  clearInterval(timer);
  $("result-title").textContent = "K.O.";
  $("result").classList.add("lost");
  $("result-summary").textContent = message;
  $("video").hidden = $("player").hidden = $("renditions").hidden = true;
  $("download").textContent = "";
  show("result");
}

$("video").addEventListener("error", () => {
  if (!$("video").hidden) $("play-error").textContent =
    "The browser could not play this file. Download it and open it with VLC.";
});

$("again").addEventListener("click", () => {
  $("video").removeAttribute("src");
  $("player").removeAttribute("src");
  show("setup");
});
