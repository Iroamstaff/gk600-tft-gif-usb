// SPDX-License-Identifier: MIT
/* gallery.js - one gallery, three types: a GIF, a boot animation, a theme. Two lists: what the community shares, asked for when the user
   opens it and not before; and the GIFs and the boot animations of it that are on this PC. The view of the themes holds both, beside the cards
   of its own themes (gk600/features/theme/view4.js).

   To install something: the panel downloads it, compares it with what the list announced, checks it, and keeps it on this PC. A GIF or a boot
   animation is then in the draft too, like a file of the user. Nothing goes to the keyboard from here. When something waits in the draft
   already, the panel says so before it does anything (draft_waits), and the user decides.

   Names and descriptions are written by others: they are shown as text, never as anything else. */

import { choice, icon, lock, make } from "/app/dom.js";

const TYPES = ["gif", "boot", "theme"];
const VIEWS = 488 / 160;                                   // a picture of the lists: three views of the screen, 4 dots apart
const BEST = { gif: 1, boot: 2, theme: 1 };                // the one that is shown: the middle of a GIF, the end of a boot animation, a menu

/* What is open in place of the keyboard, as the address says it: a page, and the type that is looked at ("shared-gif"). */
export const read = (what) => { const [page, type] = String(what || "").split("-"); return { page, type: TYPES.includes(type) ? type : "all" }; };
export const address = (page, type) => (type === "all" ? page : `${page}-${type}`);

/* The way in from the tab of a GIF or of a boot animation: what the community shares of the same type. alone: only the pictogram. */
export const way = (ctx, alone) => make("button", { type: "button", class: alone ? "icon-button" : "link", "t-label": alone && "gallery.title", "data-do": "gallery", on: { click: () => ctx.go("theme", address("shared", ctx.def.id)) } },
  icon("layers"), !alone && make("span", { w: "gallery.title" }));

/* The pictures of the lists, asked for once each. */
export class Thumbs {
  constructor(ctx) { this.ctx = ctx; this.urls = new Map(); }

  show(path, view) {
    const { ctx, urls } = this, img = make("img", { alt: "", hidden: true }), none = make("span", { class: "help", hidden: true }, ctx.t("gallery.noPicture"));
    img.style.setProperty("--view", view); img.style.setProperty("--views", VIEWS);
    if (!urls.has(path)) urls.set(path, ctx.panel.get(path).then((blob) => URL.createObjectURL(blob)));
    urls.get(path).then((url) => { img.src = url; img.hidden = false; }, () => { urls.delete(path); none.hidden = false; });
    return make("span", { class: "thumb" }, img, none);
  }

  /* Another file under the same address: its picture is asked for again. */
  forget(test) { for (const [path, url] of this.urls) if (test(path)) { this.urls.delete(path); url.then(URL.revokeObjectURL, () => {}); } }
}

export class Gallery {
  /* view: what the themes' own view does. replace(theme): asks before the one of this PC is replaced, a promise; came(id): there is another
     one under this name; other(): what to offer when the gallery cannot be reached; paint(): the draft may have changed. */
  constructor(ctx, thumbs, view) {
    Object.assign(this, { ctx, thumbs, view, page: null, type: "all", clips: [], list: null, error: null, loading: false, busy: null, wrong: {} });
    this.filter = choice(["all", ...TYPES].map((type) => [type, make("span", { w: "gallery." + type })]), (type) => ctx.go("theme", address(this.page, type)), { class: "seg words", "t-label": "gallery.type" });
    this.refresh = this.button("theme.refresh", "refresh", () => this.load(true), { "data-do": "refresh" });
    this.tools = make("div", { class: "row filter" }, this.filter.el, this.refresh);
    this.shared = make("div", { class: "stack" });
    this.kept = make("div", { class: "stack" });
    this.voice = make("p", { class: "unseen", role: "status" });
  }

  button(word, pic, click, props = {}, cls = "small") {
    return make("button", Object.assign({ type: "button", class: "btn " + cls, on: { click } }, props), icon(pic), make("span", { w: word }, this.ctx.t(word)));
  }

  name(e) { const { en } = e.name, own = e.name[this.view.lang()]; return own || en || Object.values(e.name)[0] || e.id; }

  /* Is this very file in the draft, waiting to be sent? */
  waits(e) { const { pending, prepared } = this.ctx.screen.state(e.type) || {}; return e.type !== "theme" && !!pending && !!prepared && prepared.clip === e.sign; }

  /* ---------------------------------------------------------------- where the user is */
  /* page: "local", "shared", or something else that is not a list. */
  open(page, type) {
    const before = this.page;
    Object.assign(this, { page, type });
    this.filter.show(type);
    if (page === "shared" && before !== "shared" && !this.loading) this.load(false);
    else this.paint();
  }

  /* The ones of this PC, as the panel says them. */
  update(clips) { this.clips = clips; this.paint(); }

  async load(force) {
    if (this.loading) return;
    Object.assign(this, { loading: true, error: null, wrong: {} });
    this.paint();
    try { this.list = (await this.ctx.panel.get("/api/community" + (force ? "?force=1" : ""))).items; } catch (e) { this.error = e.key; }
    this.loading = false;
    this.paint();
  }

  /* ---------------------------------------------------------------- what the user does */
  async install(e) {
    const theme = e.type === "theme";
    if (this.busy || theme && e.update && !await this.view.replace(e)) return;
    await this.run(e, "gallery.installing", async () => {
      const done = await this.request(e, "/api/community/install", { id: e.id, load: !theme, lang: this.view.lang() });
      if (theme) this.view.came(e.id);
      await this.recount();
      return done;
    });
  }

  async use(e) { await this.run(e, "gallery.preparing", () => this.request(e, "/api/community/load", { type: e.type, id: e.id, lang: this.view.lang() })); }

  /* One at a time. what(): what was asked in the end, or null when the user changed his mind. */
  async run(e, doing, what) {
    if (this.busy) return;
    Object.assign(this, { busy: e, doing, wrong: {} });
    this.paint();
    let done = null;
    try {
      done = await what();
      if (done && done.load !== false && e.type !== "theme") await this.ctx.screen.loaded(e.type);
    } catch (error) { this.wrong[e.id] = error.key || "failed"; }           // what was on this PC is as it was
    this.busy = null;
    if (done) this.voice.textContent = this.ctx.t(this.waits(e) ? "gallery.isInDraft" : "gallery.isHere", { name: this.name(e) });
    this.paint();
    this.view.paint();
    this.ctx.now();
  }

  /* What the panel is asked, and asked again once the user has said what becomes of what waits. */
  async request(e, path, body) {
    try { await this.ctx.panel.post(path, body); return body; }
    catch (error) {
      if (error.key !== "draft_waits") throw error;
      const more = await this.decide(e, "load" in body);
      return more && this.request(e, path, Object.assign({}, body, more));
    }
  }

  /* Something waits in the draft already: a file, or the boot animation of the theme. fresh: this one is not on this PC yet. */
  async decide(e, fresh) {
    const { ctx } = this, { t } = ctx;
    let only = false;
    await ctx.screen.fresh(e.type);
    const { pending, prepared, draft } = ctx.screen.state(e.type) || {}, name = this.name(e);
    const text = pending && prepared ? t("gallery.waitsFile", { other: prepared.name, name }) : t("gallery.waitsTheme", { other: (draft && draft.name) || "", name });
    const yes = await ctx.ask({ title: "gallery.waits", body: [text, t("gallery.nothingSent")], yes: "gallery.replace", other: fresh ? { word: "gallery.only", run: () => { only = true; }, leaves: true } : undefined });
    return yes ? { replace: true } : only ? { load: false } : null;
  }

  async remove(e) {
    const { ctx } = this, body = [ctx.t("gallery.removeText", { name: this.name(e) })].concat(this.waits(e) ? ctx.t("gallery.removeKept") : []);
    if (this.busy || !await ctx.ask({ title: "gallery.remove", body, yes: "gallery.remove" })) return;
    this.wrong = {};
    try { await ctx.panel.post("/api/community/remove", { type: e.type, id: e.id }); } catch (error) { this.wrong[e.id] = error.key; }
    await ctx.screen.fresh("theme");
    await this.recount();
    this.paint();
    ctx.now();
  }

  /* Which ones of the shared list are on this PC now. When it cannot be had again, it stays as it was. */
  async recount() { if (this.list) try { this.list = (await this.ctx.panel.get("/api/community")).items; } catch (e) { /* out of reach by now */ } }

  /* ---------------------------------------------------------------- what is shown */
  paint() {
    if (this.page !== "shared" && this.page !== "local") return;
    const { activeElement } = document, inside = [this.shared, this.kept].find((el) => el.contains(activeElement)), row = inside && activeElement.closest("[data-entry]");
    const back = row && [row.dataset.entry, activeElement.dataset.do];
    lock(this.refresh, this.loading || !!this.busy);
    this.refresh.hidden = this.page !== "shared";
    if (this.page === "shared") this.paintShared(); else this.paintKept();
    if (!inside) return;                                   // the list was drawn again under the focus: the same button has it, or what is nearest
    const [entry, what] = back || [], again = entry && inside.querySelector(`[data-entry="${entry}"] [data-do="${what}"]`);
    (again || this.filter.el.querySelector("input:checked")).focus({ preventScroll: true });
  }

  paintShared() {
    const { ctx, list, type } = this, { t } = ctx;
    if (this.loading && !list) return void this.shared.replaceChildren(make("p", { class: "card lead", role: "status" }, t("gallery.reading")));
    if (this.error) {
      const own = type === "all" || type === "theme" ? null : this.button("gallery.own", "folder", () => ctx.go(type), { "data-do": "own" }, "");
      return void this.shared.replaceChildren(make("section", { class: "card says", "data-role": "offline", role: "status" }, make("header", {}, make("span", { class: "tile" }, icon("offline")),
        make("div", {}, make("h2", {}, t("gallery.offline")), make("p", { class: "lead" }, t(this.error === "community_offline" ? "gallery.offlineHelp" : "e_" + this.error)))),
        make("div", { class: "actions" }, this.button("nav.retry", "refresh", () => this.load(true), { "data-do": "retry" }, "main"), this.button("gallery.seeLocal", "layers", () => ctx.go("theme", address("local", type)), {}, ""), own)), ...(own ? [] : [this.view.other()]));
    }
    const shown = (list || []).filter((e) => type === "all" || e.type === type);
    if (!shown.length) return void this.shared.replaceChildren(make("p", { class: "card lead", "data-role": "none", role: "status" }, t("gallery.none." + type)));
    this.shared.replaceChildren(make("p", { class: "help" }, t("gallery.source")), ...shown.map((e) => this.row(e, `/api/community/preview/${encodeURIComponent(e.id)}?lang=${this.view.lang()}&v=${e.sign}`, this.can(e))));
  }

  paintKept() {
    const { ctx, type } = this, { t } = ctx, out = [];
    for (const kind of ["gif", "boot"]) {
      const mine = this.clips.filter((c) => c.type === kind);
      if (type !== kind && (type !== "all" || !mine.length)) continue;
      if (type === "all") out.push(make("h2", {}, t("gallery." + kind)));
      if (!mine.length) out.push(make("div", { class: "card", "data-role": "none" }, make("p", { class: "lead" }, t("gallery.empty." + kind)), make("div", { class: "actions" }, this.button("gallery.browse", "layers", () => ctx.go("theme", address("shared", kind)), { "data-do": "browse" }, ""))));
      out.push(...mine.map((c) => this.row(c, `/api/community/clip/${kind}/${encodeURIComponent(c.id)}?v=${c.sign}`, this.can(Object.assign({ installed: true }, c)), true)));
    }
    this.kept.replaceChildren(...out);
  }

  /* What can be done with it now: a word, its pictogram, what a click does. Without a click: the reason why not. */
  can(e) {
    const { ctx } = this;
    if (this.busy && this.busy.id === e.id && this.busy.type === e.type) return [this.doing, "receive"];
    if (e.clash) return ["gallery.clash", "lock"];
    if (!e.installed) return ["gallery.install", "receive", () => this.install(e)];
    if (e.update) return ["gallery.update", "refresh", () => this.install(e)];
    if (e.type === "theme") return ["gallery.seeLocal", "check", () => ctx.go("theme", address("local", this.type))];
    return this.waits(e) ? ["gallery.see." + e.type, "check", () => ctx.go(e.type)] : ["gallery.use", "plus", () => this.use(e)];
  }

  row(e, picture, [word, pic, click], kept) {
    const { ctx } = this, { t } = ctx, text = e.description[this.view.lang()] || e.description.en || Object.values(e.description)[0], why = `${kept ? "kept" : "shared"}-${e.type}-${e.id}`;
    const facts = [e.version && "v" + e.version, t("gallery.size", { n: Math.ceil(e.size / 1024) }), e.info && e.info.frames > 1 && t("gallery.length", { n: e.info.frames, s: ctx.count(e.info.seconds) })].filter(Boolean).join(" / ");
    const b = this.button(word, pic, click, { "data-do": "install", "aria-describedby": why });
    lock(b, !click || !!this.busy);
    return make("article", { class: "card shared", "data-entry": `${e.type}-${e.id}`, [kept ? "data-clip" : "data-shared"]: e.id }, this.thumbs.show(picture, BEST[e.type]),
      make("div", { class: "what" }, make("div", { class: "title" }, make("h2", {}, this.name(e)), make("span", { class: "chip" }, ctx.nameOf(e.type)), this.waits(e) && make("span", { class: "chip", "data-role": "in-draft" }, make("i", { class: "dot" }), t("gallery.inDraft"))),
        text && make("p", { class: "help" }, text), e.author && make("p", { class: "help" }, t("gallery.by", { name: e.author })), make("p", { class: "measure", id: why }, facts),
        this.wrong[e.id] && make("p", { class: "hint", role: "alert" }, icon("warning"), make("span", {}, t("e_" + this.wrong[e.id])))),
      make("div", { class: "actions" }, b, kept && make("button", { type: "button", class: "icon-button", "data-do": "remove", "aria-label": t("gallery.removeOne", { name: this.name(e) }), title: t("gallery.remove"), "aria-disabled": !!this.busy, on: { click: () => this.remove(e) } }, icon("trash"))));
  }
}
