const $ = id => document.getElementById(id);
const ctx = new AudioContext(), cv = $("wave"), g = cv.getContext("2d");
let buf, peaks, src, py;
const say = t => $("msg").textContent = t;
const sel = () => [+$("start").value, +$("end").value];

$("file").onchange = e => load(e.target.files[0]);
const dz = $("drop");
dz.ondragover = e => { e.preventDefault(); dz.classList.add("over"); };
dz.ondragleave = () => dz.classList.remove("over");
dz.ondrop = e => { e.preventDefault(); dz.classList.remove("over"); load(e.dataTransfer.files[0]); };
async function load(f) {
  if (!f) return; ctx.resume();
  try { buf = await ctx.decodeAudioData(await f.arrayBuffer()); } catch { return say("Could not decode that file."); }
  const d = buf.getChannelData(0), n = cv.width, k = Math.ceil(d.length / n);
  peaks = Array.from({ length: n }, (_, i) => {
    let a = 0; for (let j = i * k; j < Math.min(d.length, (i + 1) * k); j++) a = Math.max(a, Math.abs(d[j])); return a;
  });
  $("start").value = 0; $("end").value = buf.duration.toFixed(2);
  say(`${f.name}: ${buf.duration.toFixed(2)}s, ${buf.sampleRate} Hz, ${buf.numberOfChannels} ch`);
  $("roll").classList.add("hide"); $("big").classList.add("hide"); draw();
}

function draw() {
  g.clearRect(0, 0, cv.width, cv.height); if (!buf) return;
  const [s, e] = sel(), h = cv.height / 2, x = t => t / buf.duration * cv.width;
  g.fillStyle = "rgba(120,160,255,.35)"; g.fillRect(x(s), 0, x(e) - x(s), cv.height);
  const grad = g.createLinearGradient(0, 0, cv.width, 0); grad.addColorStop(0, "#ff5fa2"); grad.addColorStop(.5, "#7c5cff"); grad.addColorStop(1, "#29d3ff");
  g.fillStyle = grad; peaks.forEach((p, i) => g.fillRect(i, h - p * h, 1, Math.max(2, p * h * 2)));
  if (playing) { g.fillStyle = "#fff"; g.fillRect(x(ctx.currentTime - t0 + sel()[0]), 0, 2, cv.height); }
}
let playing = false, t0 = 0;
function tick() { draw(); if (playing) requestAnimationFrame(tick); }
["start", "end"].forEach(i => $(i).oninput = draw);

const at = e => Math.min(1, Math.max(0, (e.clientX - cv.getBoundingClientRect().left) / cv.clientWidth)) * (buf?.duration ?? 0);
let anchor = null;
cv.onpointerdown = e => { if (buf) { anchor = at(e); cv.setPointerCapture(e.pointerId); } };
cv.onpointermove = e => {
  if (anchor === null) return;
  const t = at(e); $("start").value = Math.min(anchor, t).toFixed(2); $("end").value = Math.max(anchor, t).toFixed(2); draw();
};
cv.onpointerup = () => anchor = null;

function slice() { // selection as per-channel arrays with fades and optional normalize
  const [s, e] = sel(), sr = buf.sampleRate, fade = Math.min(+$("fade").value * sr | 0, (e - s) * sr / 2 | 0);
  const ch = Array.from({ length: buf.numberOfChannels }, (_, c) => buf.getChannelData(c).slice(s * sr | 0, e * sr | 0));
  let pk = 0;
  for (const d of ch) {
    for (let i = 0; i < fade; i++) { d[i] *= i / fade; d[d.length - 1 - i] *= i / fade; }
    for (const v of d) pk = Math.max(pk, Math.abs(v));
  }
  if ($("norm").checked && pk > 0) ch.forEach(d => d.forEach((v, i) => d[i] = v * .99 / pk));
  return ch;
}

function wav(ch, sr) {
  const n = ch[0].length, c = ch.length, o = new DataView(new ArrayBuffer(44 + n * c * 2));
  const w = (p, s) => [...s].forEach((x, i) => o.setUint8(p + i, x.charCodeAt(0)));
  w(0, "RIFF"); o.setUint32(4, 36 + n * c * 2, true); w(8, "WAVEfmt "); o.setUint32(16, 16, true);
  o.setUint16(20, 1, true); o.setUint16(22, c, true); o.setUint32(24, sr, true); o.setUint32(28, sr * c * 2, true);
  o.setUint16(32, c * 2, true); o.setUint16(34, 16, true); w(36, "data"); o.setUint32(40, n * c * 2, true);
  for (let i = 0; i < n; i++) for (let j = 0; j < c; j++)
    o.setInt16(44 + (i * c + j) * 2, Math.max(-1, Math.min(1, ch[j][i])) * 32767, true);
  return o;
}

function save(data, name, type) {
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([data], { type })), download: name });
  a.click(); URL.revokeObjectURL(a.href);
}

const need = f => async () => { if (!buf) return say("Load a file first."); try { await f(); } catch (e) { say("Error: " + e.message); } };

$("play").onclick = need(() => {
  src?.stop(); const [s, e] = sel();
  src = ctx.createBufferSource(); src.buffer = buf; src.connect(ctx.destination); src.start(0, s, e - s);
  playing = true; t0 = ctx.currentTime; src.onended = () => { playing = false; draw(); }; tick();
});
$("cut").onclick = need(() => { save(wav(slice(), buf.sampleRate), "cut.wav", "audio/wav"); say("Exported cut.wav"); });

// Pyodide (Python compiled to wasm) runs the same core.py the TUI uses.
async function core() {
  if (py) return py;
  say("Loading Python (wasm), first run only...");
  py = await loadPyodide(); await py.loadPackage("numpy");
  py.FS.writeFile("core.py", await (await fetch("core.py")).text());
  return py;
}
async function run(code) {
  const [s, e] = sel(), sr = buf.sampleRate, ch = slice();
  const mono = new Float32Array(ch[0].length).map((_, i) => ch.reduce((a, d) => a + d[i], 0) / ch.length);
  const p = await core(); p.globals.set("X", mono); p.globals.set("SR", sr);
  return p.runPython(`import core, numpy as np, base64\nx = np.asarray(X.to_py(), dtype=np.float32)\n${code}`);
}
$("midi").onclick = need(async () => {
  say("Analysing...");
  const r = JSON.parse(await run("import json\njson.dumps([base64.b64encode(core.to_midi(x, SR)).decode(), core.notes(x, SR)])"));
  save(Uint8Array.from(atob(r[0]), c => c.charCodeAt(0)), "out.mid", "audio/midi");
  roll(r[1]); say(`Exported out.mid with ${r[1].length} notes`);
});
$("bpm").onclick = need(async () => {
  const b = (await run("core.bpm(x, SR)")).toFixed(1), el = $("big");
  el.textContent = b + " BPM"; el.classList.remove("hide", "pop"); void el.offsetWidth; el.classList.add("pop"); say("Tempo found.");
});
function roll(ns) {
  const c = $("roll"), r = c.getContext("2d"); c.classList.remove("hide"); r.clearRect(0, 0, c.width, c.height);
  if (!ns.length) return;
  const T = ns.at(-1)[1], lo = Math.min(...ns.map(n => n[2])) - 1, hi = Math.max(...ns.map(n => n[2])) + 2, rh = c.height / (hi - lo);
  ns.forEach(([a, b, n, v]) => { r.fillStyle = `hsl(${(n % 12) * 30} 90% 62%)`; r.fillRect(a / T * c.width, c.height - (n - lo + 1) * rh, Math.max(3, (b - a) / T * c.width), rh - 1); });
}

