// Photos are kept on the phone first and sent when there is a network. Nothing is lost if the page closes.
const NAMES = { angular_leaf_spot: "Angular leaf spot", bean_rust: "Bean rust", healthy: "Healthy" };
const SIDE = 500;
const open = new Promise((ok, no) => {
  const r = indexedDB.open("leafcheck", 1);
  r.onupgradeneeded = () => r.result.createObjectStore("photos", { keyPath: "id" });
  r.onsuccess = () => ok(r.result);
  r.onerror = () => no(r.error);
});
async function store(mode, act) {
  const s = (await open).transaction("photos", mode).objectStore("photos");
  return new Promise((ok, no) => { const r = act(s); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
}
const all = async () => (await store("readonly", s => s.getAll())).sort((a, b) => b.at - a.at);
const save = p => store("readwrite", s => s.put(p));

async function shrink(file) {
  const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
  const k = Math.min(1, SIDE / Math.max(bmp.width, bmp.height));
  const c = Object.assign(document.createElement("canvas"), { width: Math.round(bmp.width * k), height: Math.round(bmp.height * k) });
  c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  return new Promise(ok => c.toBlob(ok, "image/jpeg", 0.8));
}

let busy = false;
async function send() {
  if (busy) return;
  busy = true;
  try {
    for (const p of (await all()).reverse()) {
      if (p.done) continue;
      const f = new FormData();
      f.append("id", p.id);
      f.append("photo", new File([p.jpeg], "leaf.jpg", { type: "image/jpeg" }));
      let r;
      try { r = await fetch("/check", { method: "POST", body: f }); } catch { break; }  // no network: keep it for later
      const j = await r.json().catch(() => ({}));
      if (r.ok) await save({ ...p, ...j, done: true });
      else if (r.status === 413 || r.status === 415) await save({ ...p, retake: j.detail, done: true });
      else { p.note = j.detail; await save(p); break; }  // budget or server trouble: try again later
      await draw();
    }
  } finally { busy = false; await draw(); }
}

const urls = new Map();
async function draw() {
  const list = await all(), wait = list.filter(p => !p.done).length;
  document.getElementById("net").textContent = wait
    ? `${wait} ${wait === 1 ? "photo is" : "photos are"} waiting for a network. You can keep taking photos.`
    : "Hold one leaf in the middle of the photo, in daylight.";
  document.getElementById("list").replaceChildren(...list.map(p => {
    const li = document.createElement("li"), img = new Image(), d = document.createElement("div");
    if (!urls.has(p.id)) urls.set(p.id, URL.createObjectURL(p.jpeg));
    img.src = urls.get(p.id); img.alt = "Leaf photo";
    const add = (tag, text, cls = "") => d.append(Object.assign(document.createElement(tag), { textContent: text, className: cls }));
    if (!p.done) { add("b", "Waiting"); add("small", p.note || "Saved on this phone."); }
    else if (p.retake) { add("b", "Take it again", "warn"); add("small", p.retake); }
    else {
      if (p.ask_expert) { add("b", "Not sure, ask an expert", "warn"); add("small", `Perhaps ${NAMES[p.label].toLowerCase()}. ${p.seen}`); }
      else { add("b", NAMES[p.label]); add("small", p.seen); }
      const s = document.createElement("select"); s.setAttribute("aria-label", "Expert's answer");
      s.append(new Option("Expert's answer", ""), ...Object.entries(NAMES).map(([k, v]) => new Option(v, k)));
      s.value = p.correct || "";
      s.onchange = async () => {
        const f = new FormData(); f.append("id", p.id); f.append("label", s.value);
        try { if ((await fetch("/correct", { method: "POST", body: f })).ok) await save({ ...p, correct: s.value }); else s.value = p.correct || ""; }
        catch { s.value = p.correct || ""; }
      };
      d.append(s);
    }
    li.append(img, d); return li;
  }));
}

document.getElementById("cam").onchange = async e => {
  const file = e.target.files[0]; e.target.value = "";
  if (!file) return;
  await save({ id: crypto.randomUUID(), at: Date.now(), jpeg: await shrink(file), done: false });
  await draw(); send();
};
addEventListener("online", send);
setInterval(send, 30000);
navigator.serviceWorker?.register("sw.js");
draw().then(send);
