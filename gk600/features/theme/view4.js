// SPDX-License-Identifier: MIT
/* The themes, in the interface of step 4. Beside the keyboard: the theme that was chosen, and how it is prepared. In the
   place of the keyboard (ctx.over), when the user opens it: the gallery (gallery.js), with the themes of this PC, the GIFs and the
   boot animations that came from the community, and what the community shares; the import of a theme from a file. Choosing a theme
   prepares it; nothing here writes to the keyboard. */

import { Picture, chip, choice, icon, lock, make, note, picker, save, tabs, tick } from "/app/dom.js";
import { Gallery, Thumbs, address, read } from "/app/gallery.js";

const PAGES = ["local", "shared"];
const EXT = ".gk600theme.zip";
const PICS = { gif: "image", home: "image", boot: "play" };                    // the files of the user

let ctx, state = null, page = null, type = "all", listed = "";
const $ = {}, cards = new Map();
const file = { it: null, about: null, error: null, busy: false, names: null, done: null };

/* A word of this feature, or of the page: written now, and again when the language changes. */
const word = (w, props = {}) => make("span", Object.assign({ w }, props), ctx.t(w));
const act = (w, pic, cls, run, attrs = {}) => make("button", Object.assign({ type: "button", class: "btn " + cls, on: { click: run } }, attrs), pic && icon(pic), word(w));
const inLang = (texts, id = "") => (texts && (texts[state.lang] || texts.en || Object.values(texts)[0])) || id;
const mine = (id) => state.themes.find((x) => x.id === id);
/* What was sent last, as far as this panel knows. */
const sent = () => (state.held && state.held.active ? state.held : null);
/* How the draft of the screen is wished: the one that is being prepared already counts. And its theme, or null. */
const wish = () => (ctx.screen.running ? ctx.screen.last : state.pending && state.prepared ? state.prepared.wish : { theme: null });
const chosen = () => mine(wish().theme) || null;

const picture = (id) => `/api/theme/preview/${encodeURIComponent(id)}?lang=${state.lang}`;

/* Another file under the same name: its pictures are asked for again. */
function forget(id) { $.thumbs.forget((path) => path.startsWith(`/api/theme/preview/${encodeURIComponent(id)}?`)); listed = ""; }

/* Is the user looking at files that are not themes? They have a tab each. */
const elsewhere = () => page && page !== "import" && (type === "gif" || type === "boot");
/* Where the draft is, for what he is looking at. */
const draft = () => (elsewhere() ? ctx.go(type) : ctx.go("theme", "local"));

/* ---------------------------------------------------------------- drawn once */
export function mount(el, context) {
  ctx = context;
  // beside the keyboard: what was chosen
  $.name = make("h2"); $.from = chip();
  $.lang = choice([["fr", "FR"], ["en", "EN"]], (lang) => ctx.screen.change({ lang }), { "aria-labelledby": "theme-lang" });
  $.boot = tick((on) => ctx.screen.change({ boot: on ? "theme" : "kept" }), word("boot"));
  $.keep = tick((on) => ctx.screen.change({ home: on ? "kept" : "theme" }), make("span", {}, word("keep"), $.home = make("span", { class: "help" })));
  $.links = make("div", { class: "rows" });
  $.drop = make("button", { type: "button", class: "icon-button", "data-do": "drop", on: { click: drop } }, icon("close"));
  $.chosen = make("div", { class: "rows" }, make("header", { class: "row tall" }, $.name, $.from, $.drop), make("div", { class: "row" }, word("lang", { id: "theme-lang" }), $.lang.el), $.boot.el, $.keep.el, $.links);
  $.last = make("h2"); $.lastText = make("p", { class: "lead" });
  $.none = make("div", { class: "stack" }, $.last, $.lastText);
  $.see = act("see", "layers", "wide", () => ctx.go("theme", "local"), { "data-do": "see" });
  $.problem = note("warning", { role: "alert" });
  $.now = make("p", { class: "lead" });
  $.layers = make("div", { class: "stack", hidden: true });
  $.files = make("div", { class: "rows" });
  $.current = make("div", { class: "stack" }, make("h2", { w: "current" }), $.now, $.layers, $.files, note("info", { w: "harmless" }));
  el.append($.none, $.chosen, $.current, $.problem, $.see);

  // its own button, when the draft is not what the user is looking at
  $.why = note("info", { id: "theme-why" });
  $.go = act("backToDraft", "back", "main", () => (page === "import" && !file.done ? installFile() : draft()), { "aria-describedby": "theme-why" });

  // in the place of the keyboard
  $.file = picker(".zip,.json", check, { "data-do": "file" });
  $.back = make("button", { type: "button", class: "back", on: { click: () => (page === "import" ? ctx.go("theme", "local") : ctx.go(elsewhere() ? type : "theme")) } }, icon("back"), make("span"));
  $.export = act("export", "send", "small", () => exportTheme(chosen()), { "data-do": "export" });
  $.head = make("header", { class: "head" }, make("h1", { tabindex: "-1", w: "gallery.title" }), make("div", { class: "actions" }, act("import", "receive", "small", () => { fresh(); ctx.go("theme", "import"); }, { "data-do": "import" }), $.export));
  $.tabs = tabs(PAGES.map((id) => [id, { w: "gallery." + id }]), (id) => ctx.go("theme", address(id, type)), { label: "gallery.title", panel: "themes" });
  $.thumbs = new Thumbs(ctx);
  $.gallery = new Gallery(ctx, $.thumbs, { lang: () => state.lang, replace, came: forget, other: importHere, paint });
  $.themes = make("h2", { w: "gallery.theme" }); $.grid = make("div", { class: "grid" });
  $.local = make("div", { class: "stack" }, $.themes, $.grid, $.gallery.kept);
  $.shared = make("div", { class: "stack" }, $.gallery.shared);
  $.hint = make("span");
  $.below = make("div", { class: "row last" }, make("p", { class: "hint" }, icon("info"), $.hint), $.submit = make("a", { class: "btn small", target: "_blank", rel: "noopener noreferrer" }, icon("open"), word("gallery.submit")));
  $.pages = make("div", { id: "themes", role: "tabpanel" }, $.gallery.tools, $.local, $.shared, $.below, $.gallery.voice);
  $.import = make("div", { class: "stack" }, make("h1", { tabindex: "-1", w: "importTitle" }), make("p", { class: "lead", w: "importText" }), $.card = make("section", { class: "card", "aria-live": "polite" }), note("info", { w: "checked" }));
  ctx.over.append($.back, $.head, $.tabs.el, $.pages, $.import, $.file);
}

/* The way to another tab of the screen, with what is there. */
const link = (id, pic, text) => make("button", { type: "button", class: "link full", "data-layer": id, on: { click: () => ctx.go(id) } }, icon(pic), make("span", {}, text), icon("next"));

async function drop() {
  if (!await ctx.ask({ title: "pending.remove", text: "pending.removeText", yes: "pending.remove" })) return;
  await ctx.screen.stop();
  ctx.drop();
}

/* What takes the place of the keyboard: "local", "shared", both with the type that is looked at ("shared-gif"), "import", or null: the
   keyboard is back. */
export function open(what) {
  const before = page, to = read(what);
  page = to.page === "import" || PAGES.includes(to.page) ? to.page : what ? "local" : null;
  ({ type } = to);
  if (!state) return;
  paint();
  $.gallery.open(page, type);
  if (page === "import") paintImport();
  if (page && page !== "import" && !before) $.head.querySelector("h1").focus();
  else if (page === "import" && before !== "import") $.import.querySelector("h1").focus();
}

/* ---------------------------------------------------------------- the themes of this PC */
function card(theme) {
  const c = { chips: make("span", { class: "chips-row" }), mark: make("span", { class: "mark" }), name: make("strong") };
  c.el = make("button", { type: "button", class: "theme", "data-theme": theme.id, on: { click: () => choose(theme.id) } }, $.thumbs.show(picture(theme.id), 0), make("span", { class: "row" }, c.name, c.mark), c.chips);
  return c;
}

function paintLocal() {
  const now = chosen(), sign = JSON.stringify([state.lang, state.themes]);
  if (sign !== listed) {
    listed = sign;
    cards.clear();
    for (const theme of state.themes) cards.set(theme.id, card(theme));
    const { activeElement } = document, had = $.grid.contains(activeElement) && activeElement.dataset.theme;
    $.grid.replaceChildren(...[...cards.values()].map((c) => c.el));
    if (had && cards.has(had)) cards.get(had).el.focus();
  }
  for (const theme of state.themes) {
    const c = cards.get(theme.id), on = !!now && now.id === theme.id, chips = [theme.source === "user" && ctx.t("installed"), sent() && sent().id === theme.id && ctx.t("lastSent")].filter(Boolean);
    c.name.textContent = inLang(theme.name, theme.id);
    c.el.setAttribute("aria-pressed", on);
    if (c.mark.dataset.on !== String(on)) { c.mark.dataset.on = on; c.mark.replaceChildren(icon(on ? "check" : "next")); }
    if (c.said !== chips.join()) { c.said = chips.join(); c.chips.replaceChildren(...chips.map((text) => make("span", { class: "chip" }, text))); }
  }
  $.submit.href = state.submit;
}

function choose(id) {
  const now = chosen();
  $.wrong = null;
  if (now && now.id === id && !ctx.screen.running) return ctx.beside();       // it is the one already: its options, in a narrow window
  ctx.screen.choose(id);
  ctx.beside();
  paintLocal();
  paint();
}

/* What happens to the one of this PC, and to the draft made of it. */
function replacing(id, name) { const now = chosen(); return [ctx.t("replaceText", { name })].concat(now && now.id === id ? ctx.t("draftToo") : []); }

/* The whole theme, as a file: its pictures, its clock, no code. It stays on this PC. */
async function exportTheme(theme) {
  if (!theme) return;
  try { save(await ctx.panel.get("/api/theme/export/" + encodeURIComponent(theme.id)), theme.id + EXT); } catch (e) { say(e); }
}

async function removeTheme() {
  const theme = chosen(), name = inLang(theme.name, theme.id), on = sent() && sent().id === theme.id;
  const body = [ctx.t("removeText", { name }), ctx.t("draftToo")].concat(on ? ctx.t("removeOn") : []);
  if (!await ctx.ask({ title: "theme.remove", body, yes: "theme.remove", other: { word: "theme.exportFirst", run: () => exportTheme(theme) } })) return;
  try { await ctx.panel.post("/api/theme/remove", { id: theme.id }); forget(theme.id); } catch (e) { say(e); }
  ctx.now();
}

function say(e) { $.wrong = e && (e.key || "failed"); paint(); }

/* ---------------------------------------------------------------- the ones of the gallery */
/* Another version of one that is on this PC: he can keep the older one first. */
function replace(theme) {
  const old = mine(theme.id);
  return !old || ctx.ask({ title: "theme.update", body: replacing(theme.id, inLang(theme.name, theme.id)), yes: "theme.update", other: { word: "theme.exportFirst", run: () => exportTheme(old) } });
}

/* What can still be done when the gallery is out of reach. */
const importHere = () => make("section", { class: "card" }, make("h2", {}, icon("folder"), ctx.t("importHere")), make("p", { class: "lead" }, ctx.t("importText")),
  make("div", { class: "actions" }, act("chooseFile", "folder", "", () => $.file.click())));

/* ---------------------------------------------------------------- a file of this PC */
function fresh() { Object.assign(file, { it: null, about: null, error: null, detail: "", names: null, done: null }); }

/* The panel checks it, and says what it is and what it would replace. It is only installed after that, on another click. */
async function check(it) {
  fresh();
  Object.assign(file, { it, busy: true });
  if (page !== "import") ctx.go("theme", "import");
  paintImport();
  try {
    if (/\.json$/i.test(it.name)) file.names = await described(it);
    else file.about = await ctx.panel.send("/api/theme/import?check=1", it);
  } catch (e) { file.error = e.key || "theme_file"; file.detail = e.detail; }
  file.busy = false;
  paintImport();
  if (file.about) ctx.beside();                            // its button is there
}

/* theme.json alone: the files it speaks of, that go with it in the archive. */
async function described(it) {
  let meta = null;
  try { meta = JSON.parse(await it.text()); } catch (e) { /* not JSON at all */ }
  if (meta && meta.format === "gk600-profile") throw { key: "profile" };
  if (!meta || meta.format !== 1) throw { key: "theme_file" };
  const keys = ["atlas", "map", "home_picture", "gif", "boot", "clock", "preview"], names = keys.flatMap((k) => (meta[k] && typeof meta[k] === "object" ? Object.values(meta[k]) : [meta[k]]));
  return [...new Set(names.filter((n) => typeof n === "string"))].slice(0, 24);
}

async function installFile() {
  if (file.busy || !file.about) return;
  file.busy = true;
  paintImport();
  try { file.done = (await ctx.panel.send("/api/theme/import", file.it)).theme; file.about = null; forget(file.done.id); }
  catch (e) { file.error = e.key; file.detail = e.detail; }
  file.busy = false;
  paintImport();
  ctx.now();
}

function alert(pic, title, ...text) { return make("div", { class: "alert", role: "status" }, icon(pic), make("div", {}, make("strong", {}, title), text.filter(Boolean).map((s) => make("p", {}, s)))); }

function paintImport() {
  const t = ctx.t, { it, about, error, names, busy, done } = file, choose = (main) => act("chooseFile", "folder", main ? "main" : "", () => $.file.click(), { "data-do": "choose" });
  const kids = [];
  if (about) {
    const { theme, replaced } = about, holds = ["gif", "boot", "clock"].filter((k) => theme[k]).map((k) => t("holds." + k));
    kids.push(make("header", { class: "row" }, make("h2", {}, inLang(theme.name, theme.id)), make("span", { class: "chip" }, t("format"))),
      make("div", { class: "row" }, make("span", { class: "measure" }, it.name), make("span", { class: "measure" }, theme.id)),
      make("p", { class: "lead" }, [theme.author && t("gallery.by", { name: theme.author }), theme.version && "v" + theme.version, inLang(theme.description)].filter(Boolean).join(" · ")),
      make("p", { class: "help" }, [t("holds"), holds.join(", ") || t("holds.nothing")].join(" ")),
      replaced && alert("warning", t("replaces"), ...replacing(theme.id, inLang((mine(theme.id) || theme).name, theme.id))),
      make("div", { class: "actions" }, choose(), replaced && act("theme.exportFirst", "send", "", () => exportTheme(mine(theme.id)))));
  } else {
    if (busy) kids.push(make("p", { class: "lead" }, t("checking")));
    else if (done) kids.push(alert("check", t("done", { name: inLang(done.name, done.id) }), t("doneText")));
    else if (names) kids.push(make("p", { class: "measure" }, it.name), alert("warning", t("incomplete"), t("incompleteText"), names.join(", ")));
    else if (error) kids.push(alert("warning", t("refused"), t("e_" + error), file.detail));
    else kids.push(make("p", { class: "lead" }, t("importWhat")));
    kids.push(make("div", { class: "actions" }, choose(!done && !busy)));
  }
  $.card.replaceChildren(...kids.filter(Boolean));
  foot();
}

/* The button of the inspector: the draft is not what is being looked at. */
function foot() {
  if (page !== "shared" && page !== "import" && !elsewhere()) return ctx.foot.replaceChildren();
  const { about, busy, names, done } = file, there = page !== "import" || done;
  const [w, pic] = done && page === "import" ? ["gallery.seeLocal", "layers"] : there ? ["backToDraft", "back"] : ["installHere", about && !busy ? "receive" : "lock"];
  $.go.firstChild.replaceWith(icon(pic));
  $.go.lastChild.textContent = ctx.t(w);
  $.go.dataset.do = there ? "local" : "install";
  lock($.go, !there && (busy || !about));
  $.why.firstChild.replaceWith(icon(there ? "info" : about ? about.replaced ? "warning" : "info" : "lock"));
  $.why.lastChild.textContent = ctx.t(page !== "import" ? "stays" : done ? "doneText" : about ? about.replaced ? "replaces" : "harmless" : names ? "notEnough" : "first");
  if (!$.go.isConnected) ctx.foot.replaceChildren($.why, $.go);
}

/* ---------------------------------------------------------------- what the panel says */
function paint() {
  const theme = chosen(), away = page === "shared" || page === "import" || elsewhere();
  for (const id of PAGES) $[id].hidden = id !== page;
  $.head.hidden = $.tabs.el.hidden = $.pages.hidden = page === "import";
  $.import.hidden = page !== "import";
  $.back.lastChild.textContent = ctx.t(page === "import" ? "openLocal" : "tft.back");
  $.tabs.show(page);
  $.pages.setAttribute("aria-labelledby", "themes-" + page);
  $.themes.hidden = type !== "all" || !state.clips.length; $.grid.hidden = elsewhere();
  $.hint.textContent = ctx.t(page === "shared" ? "gallery.help" : "gallery.offlineToo");
  lock($.export, !theme);
  $.export.setAttribute("title", theme ? "" : ctx.t("pick"));

  $.none.hidden = !!theme || away; $.chosen.hidden = !theme || away; $.current.hidden = !away;
  const last = sent(), known = last && mine(last.id);
  $.last.textContent = last ? inLang(known && known.name, last.name || last.id) : ctx.t("pick");
  $.lastText.textContent = last ? ctx.t("lastText", { lang: ctx.t("in." + last.lang) }) : ctx.t("pickText");
  $.see.hidden = !!page; $.see.lastChild.textContent = ctx.t(theme ? "other" : "see");
  for (const name of ["aria-label", "title"]) $.drop.setAttribute(name, ctx.t("pending.remove"));
  paintLayers(theme);
  $.now.textContent = theme ? ctx.t("currentIs", { name: inLang(theme.name, theme.id), lang: ctx.t("in." + wish().lang) }) : ctx.t("currentNone");
  $.problem.hidden = !$.wrong;
  $.problem.lastChild.textContent = $.wrong ? ctx.t("e_" + $.wrong) : "";
  if (theme) {
    const { lang, home, boot } = wish();
    $.name.textContent = inLang(theme.name, theme.id);
    $.from.says.textContent = ctx.t(theme.source === "user" ? "installed" : "builtin");
    $.lang.show(lang);
    $.boot.el.hidden = !theme.boot; $.boot.input.checked = boot === "theme";
    $.keep.el.hidden = state.home == null; $.keep.input.checked = home === "kept"; $.home.textContent = state.home || "";
    // what the user has of his own in it, then what comes with the theme: each one has its tab
    const { parts } = state.prepared || {}, own = [["home", home], ["boot", boot]].filter(([id, from]) => from === "file" && parts && parts[id].from === "file").map(([id]) => [id, PICS[id], `${ctx.nameOf(id)} · ${parts[id].name}`]);
    const links = own.concat(ctx.layers().map((def) => [def.id, def.icon, inLang({ fr: def.texts.fr.title, en: def.texts.en.title })])), sign = JSON.stringify([state.lang, theme.source, links]);
    if (sign !== $.linked) {
      $.linked = sign;
      $.links.replaceChildren(...links.map((one) => link(...one)),
        ...(theme.source === "user" ? [make("button", { type: "button", class: "btn wide quiet", "data-do": "remove", on: { click: removeTheme } }, icon("close"), make("span", {}, ctx.t("remove")))] : []));
    }
  }
  foot();
}

/* What goes with the theme, while the draft is not on the screen. */
function paintLayers(theme) {
  const files = Object.keys(PICS).map((id) => [id, ctx.screen.state(id)]).filter(([, s]) => s && s.pending && s.prepared).map(([id, s]) => [id, PICS[id], `${ctx.nameOf(id)} · ${s.prepared.name}`]), sign = JSON.stringify(files);
  if (sign !== $.filed) { $.filed = sign; $.files.hidden = !files.length; $.files.replaceChildren(...files.map((one) => link(...one))); }
  const all = theme ? ctx.layers().map((def) => [def, ctx.layer(def.id)]).filter(([, l]) => l) : [], ids = all.map(([def]) => def.id).join();
  if (ids !== $.layered) {
    $.layered = ids;
    $.pictured = all.map(([def]) => { const p = new Picture(ctx.panel.get, "thumb"), name = make("strong"), text = make("p", { class: "help" }); return { def, p, name, text, el: make("div", { class: "row" }, p.el, make("div", { class: "what" }, name, text)) }; });
    $.layers.replaceChildren(...$.pictured.map((x) => x.el));
    $.layers.hidden = !all.length;
  }
  all.forEach(([def, l], i) => {
    const x = $.pictured[i];
    x.p.show(l.picture, state.prepared && state.prepared.item);
    x.name.textContent = ctx.nameOf(def.id); x.text.textContent = l.text;
  });
}

export function update(s) {
  const other = state && state.lang !== s.lang;
  state = s;
  if (other) { cards.clear(); listed = ""; }
  paintLocal();
  $.gallery.update(s.clips);
  if (other) { paintImport(); $.linked = ""; }
  paint();
}
