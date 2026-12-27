// KGP Eats front end. Talks to the API; without a server it runs as a demo that keeps data in this browser.
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const PRICE = { low: "Budget", mid: "Mid-range", high: "Pricier" };
const priceText = (p) => PRICE[p] || "Price not known";
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem("kgpeats." + k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem("kgpeats." + k, JSON.stringify(v)); } catch { /* private window */ } },
};
let me = store.get("me", null);
let demo = false;
let list = [];

// ---------------------------------------------------------------- data
async function api(method, path, body) {
  if (demo) return demoApi(method, path, body);
  const res = await fetch("api/" + path, {
    method, headers: { "Content-Type": "application/json", ...(me?.token ? { Authorization: "Bearer " + me.token } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401 && me && path !== "login") { me = null; store.set("me", null); account(); }
  if (!res.ok) {
    const d = (await res.json().catch(() => ({}))).detail;
    throw new Error(typeof d === "string" ? d : d?.[0] ? `${d[0].loc.at(-1)}: ${d[0].msg}` : "Something went wrong. Try again.");
  }
  return res.status === 204 ? null : res.json();
}

async function start() {
  try {
    const res = await fetch("api/eateries");
    if (!res.ok || !(res.headers.get("content-type") || "").includes("json")) throw new Error("no server");
    list = await res.json();
  } catch {
    demo = true;
    $("#demo").hidden = false;
    const seed = await (await fetch("seed.json")).json();
    const extra = store.get("added", []);
    list = [...seed.eateries, ...extra].map((e, i) => ({ id: i + 1, stars: null, reviews: 0, ...e }));
    if (me && !me.demo) me = null;
    refreshDemo();
  }
  account();
  route();
}

function refreshDemo() {
  const cs = store.get("comments", []);
  for (const e of list) {
    const mine = cs.filter((c) => c.eatery === e.id);
    e.reviews = mine.length;
    e.stars = mine.length ? Math.round((10 * mine.reduce((a, c) => a + c.stars, 0)) / mine.length) / 10 : null;
  }
}

function demoApi(method, path, body) {
  const [a, id, sub, sid] = path.split("/");
  const cs = store.get("comments", []), prices = store.get("prices", {}), added = store.get("added", []);
  const need = (role) => { if (!me) throw new Error("Please sign in"); if (role && me.role !== role) throw new Error("Only owner accounts can do this"); };
  if (a === "signup" || a === "login") return { name: body.name, role: body.role || "customer", token: "", demo: true };
  if (a === "logout") return null;
  if (a === "comments") { store.set("comments", cs.filter((c) => !(c.id === +id && c.name === me?.name))); refreshDemo(); return null; }
  if (a === "suggest") return demoSuggest(body.question);
  if (a === "owner") {
    need("owner");
    return list.filter((e) => e.owner === me.name).map((e) => ({ id: e.id, name: e.name, reviews: e.reviews, stars: e.stars, low_ratings: cs.filter((c) => c.eatery === e.id && c.stars <= 2).length }));
  }
  if (a === "eateries" && !id && method === "POST") {
    need("owner");
    if (list.some((e) => e.name.toLowerCase() === body.name.toLowerCase())) throw new Error("An eatery with that name is already listed");
    const e = { ...body, menu: [], owner: me.name, source: null };
    store.set("added", [...added, e]);
    list.push({ id: list.length + 1, stars: null, reviews: 0, ...e });
    return { id: list.length };
  }
  if (a === "eateries" && !id) return list;
  const e = list.find((x) => x.id === +id);
  if (!e) throw new Error("No such eatery");
  if (sub === "menu") {
    need("owner");
    if (e.owner !== me.name) throw new Error("You can only change your own eatery");
    const p = prices[e.name] || {};
    if (method === "DELETE") { delete p[decodeURIComponent(sid)]; } else p[body.item] = body.rupees ?? null;
    prices[e.name] = p; store.set("prices", prices); return null;
  }
  if (sub === "comments") {
    need();
    if (e.owner === me.name) throw new Error("Owners cannot rate their own eatery");
    store.set("comments", [{ id: Date.now(), eatery: e.id, name: me.name, stars: body.stars, body: body.body, at: new Date().toISOString() }, ...cs.filter((c) => !(c.eatery === e.id && c.name === me.name))]);
    refreshDemo(); return null;
  }
  return { ...e, owner: e.owner || null, comments: cs.filter((c) => c.eatery === e.id),
    menu: [...e.menu.map((m) => ({ id: m, item: m, rupees: null })), ...Object.entries(prices[e.name] || {}).map(([item, rupees]) => ({ id: encodeURIComponent(item), item, rupees }))] };
}

function demoSuggest(q) {
  const stem = (w) => (w.endsWith("s") && w.length > 3 ? w.slice(0, -1) : w);
  const stop = new Set("a an the i me my we want to eat some something with at in on near for of and or is what where can get good place places food".split(" "));
  const words = (t) => (t.toLowerCase().match(/[a-z]+/g) || []).filter((w) => !stop.has(w)).map(stem);
  const cheap = /\b(cheap|budget|sasta)\b/i.test(q), qs = new Set(words(q));
  const s = list.map((e) => { const d = new Set(words([e.name, e.area, e.about, ...e.tags, ...e.menu].join(" "))); let n = [...qs].filter((w) => d.has(w)).length; if (n && cheap) n += { low: 0.5, mid: 0, na: 0, high: -0.5 }[e.price]; return [n, e]; })
    .filter(([n]) => n > 0).sort((x, y) => y[0] - x[0]).slice(0, 3);
  return { by: "search", picks: s.map(([, e]) => ({ id: e.id, name: e.name, why: e.about })) };
}

// ---------------------------------------------------------------- drawings (no photographs, so nothing is borrowed)
const SHAPES = {
  Coffee: '<path d="M58 34h36v22a14 14 0 0 1-14 14h-8a14 14 0 0 1-14-14zM94 40h6a8 8 0 0 1 0 16h-6M68 28q-4-5 0-10M82 28q-4-5 0-10"/>',
  Dessert: '<path d="M62 44a18 18 0 0 1 36 0zM64 48l16 28 16-28z"/>',
  Bakery: '<path d="M56 70V50h48v20zM56 58q8 8 16 0t16 0 16 0M80 50V38M80 34v-3"/>',
  "Fast food": '<path d="M56 46a24 16 0 0 1 48 0zM54 52h52M56 58q6 6 12 0t12 0 12 0 12 0M56 66h48a6 6 0 0 1-6 6H62a6 6 0 0 1-6-6z"/>',
  Chinese: '<path d="M52 48h56a28 24 0 0 1-56 0zM62 42l34-20M70 44l32-16"/>',
  "South Indian": '<path d="M46 60l58-22a6 6 0 0 1 4 11L52 70a6 6 0 0 1-6-10zM56 62l4 6M72 56l4 6M88 50l4 6M112 58h16a8 8 0 0 1-16 0z"/>',
  Snacks: '<path d="M80 26l28 42H52zM68 60l6-8M84 58l6 4"/>',
  default: '<path d="M80 26a22 22 0 1 0 .1 0M80 34a14 14 0 1 0 .1 0M46 26v18M46 52v18M114 26v44M42 26v12a4 4 0 0 0 8 0V26"/>',
};
function picture(e) {
  const k = e.tags.find((t) => SHAPES[t]) || "default";
  let h = 0; for (const c of e.name) h = (h * 31 + c.charCodeAt(0)) % 360;
  return `<svg class="pic" viewBox="0 0 160 80" role="img" aria-label="Drawing for ${esc(e.name)}" preserveAspectRatio="xMidYMid slice"><rect width="160" height="80" fill="hsl(${h} 38% 34%)"/><g transform="translate(0 -8)" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">${SHAPES[k]}</g></svg>`;
}
const rating = (e) => (e.reviews ? `<span class="stars">★ ${e.stars}</span> (${e.reviews})` : "No comments yet");

// ---------------------------------------------------------------- pages
function home() {
  const areas = [...new Set(list.map((e) => e.area))].sort();
  $("#view").innerHTML = `<h1>Where to eat on campus</h1>
    <form class="ask" id="ask"><input name="q" aria-label="Describe what you want to eat" placeholder="Try: cheap paratha near Nalanda" maxlength="300" required><button>Suggest</button></form>
    <ul class="picks" id="picks" aria-live="polite"></ul>
    <div class="tools"><input id="q" type="search" aria-label="Search by name or dish" placeholder="Search by name or dish">
    <select id="area" aria-label="Area"><option value="">All areas</option>${areas.map((a) => `<option>${esc(a)}</option>`).join("")}</select>
    <select id="price" aria-label="Price"><option value="">Any price</option>${Object.entries(PRICE).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select></div>
    <p class="meta" id="count" aria-live="polite"></p><ul class="grid" id="grid"></ul>`;
  const draw = () => {
    const q = $("#q").value.trim().toLowerCase(), a = $("#area").value, p = $("#price").value;
    const hit = list.filter((e) => (!a || e.area === a) && (!p || e.price === p) && (!q || [e.name, e.about, ...e.tags, ...e.menu].join(" ").toLowerCase().includes(q)));
    $("#count").textContent = hit.length ? `${hit.length} of ${list.length} places` : "Nothing matches. Clear a filter to see more.";
    $("#grid").innerHTML = hit.map((e) => `<li><a class="card" href="#/e/${e.id}">${picture(e)}<div><h3>${esc(e.name)}</h3><p class="area">${esc(e.area)}</p><p class="meta">${priceText(e.price)} · ${rating(e)}</p></div></a></li>`).join("");
  };
  ["q", "area", "price"].forEach((i) => $("#" + i).addEventListener("input", draw));
  $("#ask").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const r = await api("POST", "suggest", { question: ev.target.q.value });
      $("#picks").innerHTML = r.picks.length ? r.picks.map((p) => `<li><a href="#/e/${p.id}"><b>${esc(p.name)}</b></a>: ${esc(p.why)}</li>`).join("") : "<li>No match. Try a dish or an area.</li>";
    } catch (x) { $("#picks").innerHTML = `<li>${esc(x.message)}</li>`; }
  });
  draw();
}

async function detail(id) {
  let e;
  try { e = await api("GET", "eateries/" + id); } catch (x) { $("#view").innerHTML = `<h1>${esc(x.message)}</h1><a href="#/">Back to all places</a>`; return; }
  const mine = me && e.owner === me.name;
  $("#view").innerHTML = `<p><a href="#/">All places</a></p><div class="split"><section>${picture(e)}<h1>${esc(e.name)}</h1>
    <p class="meta">${esc(e.area)} · ${priceText(e.price)} · ${rating(e)}</p><p>${esc(e.about)}</p>${e.source ? `<p class="meta">Source: ${esc(e.source)}</p>` : ""}
    <h2>Menu</h2><ul class="menu">${e.menu.map((m) => `<li><span>${esc(m.item)}</span><span>${m.rupees ? "₹" + m.rupees : "Price not listed"}${mine ? ` <button class="plain small" data-drop="${esc(m.id)}">Remove</button>` : ""}</span></li>`).join("") || "<li>No items yet</li>"}</ul>
    ${mine ? `<form id="item" class="tools"><input name="item" aria-label="Dish" placeholder="Dish" required minlength="2" maxlength="60"><input name="rupees" type="number" min="1" max="5000" aria-label="Price in rupees" placeholder="₹"><button>Save dish</button></form>` : ""}</section>
    <section><h2>Comments</h2>${mine ? "" : me ? `<form id="comment"><label>Rating<select name="stars">${[5, 4, 3, 2, 1].map((n) => `<option value="${n}">${n} star${n > 1 ? "s" : ""}</option>`).join("")}</select></label><label>Comment<textarea name="body" rows="3" required minlength="3" maxlength="500"></textarea></label><button>Post comment</button></form>` : `<p><button class="plain" id="signin2">Sign in to comment</button></p>`}
    <p class="error" id="err" role="alert"></p><ul class="comments">${e.comments.map((c) => `<li><b>${esc(c.name)}</b> <span class="stars">${"★".repeat(c.stars)}</span><p>${esc(c.body)}</p>${me?.name === c.name ? `<button class="plain small" data-del="${c.id}">Delete</button>` : ""}</li>`).join("") || "<li>Be the first to comment.</li>"}</ul></section></div>`;
  const act = (f) => async (ev) => { ev.preventDefault(); try { await f(ev); await reload(); detail(id); } catch (x) { $("#err").textContent = x.message; } };
  $("#signin2")?.addEventListener("click", () => sign("login"));
  $("#comment")?.addEventListener("submit", act((ev) => api("POST", `eateries/${id}/comments`, { stars: +ev.target.stars.value, body: ev.target.body.value.trim() })));
  $("#item")?.addEventListener("submit", act((ev) => api("POST", `eateries/${id}/menu`, { item: ev.target.item.value.trim(), rupees: +ev.target.rupees.value || null })));
  document.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", act(() => api("DELETE", "comments/" + b.dataset.del))));
  document.querySelectorAll("[data-drop]").forEach((b) => b.addEventListener("click", act(() => api("DELETE", `eateries/${id}/menu/${b.dataset.drop}`))));
}

async function ownerPage() {
  if (me?.role !== "owner") { location.hash = "#/"; return; }
  const rows = await api("GET", "owner/summary");
  $("#view").innerHTML = `<h1>Your eateries</h1>${rows.length ? `<table><thead><tr><th>Name</th><th class="n">Comments</th><th class="n">Rating</th><th class="n">2 stars or less</th></tr></thead><tbody>${rows.map((r) => `<tr><td><a href="#/e/${r.id}">${esc(r.name)}</a></td><td class="n">${r.reviews}</td><td class="n">${r.stars ?? "–"}</td><td class="n">${r.low_ratings}</td></tr>`).join("")}</tbody></table>` : "<p>You have not added an eatery yet.</p>"}
    <h2>Add an eatery</h2><form id="add"><label>Name<input name="name" required minlength="2" maxlength="60"></label><label>Location<input name="area" required minlength="2" maxlength="80"></label>
    <label>Price<select name="price">${Object.entries(PRICE).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select></label><label>What it is known for<input name="about" required minlength="5" maxlength="200"></label><p class="error" id="err" role="alert"></p><button>Add eatery</button></form>`;
  $("#add").addEventListener("submit", async (ev) => {
    ev.preventDefault(); const f = new FormData(ev.target);
    try { const r = await api("POST", "eateries", { ...Object.fromEntries(f), tags: [] }); await reload(); location.hash = "#/e/" + r.id; } catch (x) { $("#err").textContent = x.message; }
  });
}

const reload = async () => { if (!demo) list = await api("GET", "eateries"); };

// ---------------------------------------------------------------- account
function account() {
  $("#account").innerHTML = me ? `${me.role === "owner" ? '<a href="#/owner">Your eateries</a>' : ""}<span>${esc(me.name)}</span><button class="plain" id="out">Sign out</button>` : '<button class="plain" id="in">Sign in</button><button id="up">Create account</button>';
  $("#in")?.addEventListener("click", () => sign("login"));
  $("#up")?.addEventListener("click", () => sign("signup"));
  $("#out")?.addEventListener("click", async () => { await Promise.resolve(api("POST", "logout")).catch(() => {}); me = null; store.set("me", null); account(); route(); });
}

function sign(kind) {
  const d = $("#dialog"), up = kind === "signup";
  d.innerHTML = `<form><h2 style="margin-top:0">${up ? "Create account" : "Sign in"}</h2><label>Name<input name="name" required minlength="3" maxlength="30" autocomplete="username"></label>
    ${demo ? "" : `<label>Password<input name="password" type="password" required minlength="8" autocomplete="${up ? "new-password" : "current-password"}"></label>`}
    ${up || demo ? '<label>I am a<select name="role"><option value="customer">Customer</option><option value="owner">Eatery owner</option></select></label>' : ""}
    <p class="error" role="alert"></p><div class="row"><button type="button" class="plain" value="x">Cancel</button><button>${up ? "Create account" : "Sign in"}</button></div></form>`;
  $("[value=x]", d).addEventListener("click", () => d.close());
  $("form", d).addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try { me = await api("POST", kind, Object.fromEntries(new FormData(ev.target))); store.set("me", me); d.close(); account(); route(); } catch (x) { $(".error", d).textContent = x.message; }
  });
  d.showModal();
}

function route() {
  const m = location.hash.match(/^#\/e\/(\d+)$/);
  if (m) detail(+m[1]); else if (location.hash === "#/owner") ownerPage(); else home();
  scrollTo(0, 0);
}
addEventListener("hashchange", route);
start();
