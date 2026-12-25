// SPDX-License-Identifier: MIT
/* media.js - what the views of the user's files have in common (the GIF, the home picture, the boot animation): the name of
   the file, the way to choose another one or to drop it, how it fits its place. The panel keeps the file: the page only
   shows what is ready.

   A view brings two words of its own: "drop" and "formats", for the place where a file can be dropped. */

import { choice, icon, make, newId, picker } from "/app/dom.js";

export class UserFile {
  /* ready(): the panel has another file, or the same one fitted another way. out(): the user takes it away. */
  constructor(ctx, ready, out) {
    Object.assign(this, { ctx, ready });
    const frame = newId("frame");
    this.input = picker(ctx.def.accepts.join(","), (file) => this.take(file), { "data-do": "file" });
    this.name = make("span", { class: "measure name" });
    this.pick = make("button", { type: "button", class: "btn small", "data-do": "choose", on: { click: () => this.open() } }, icon("folder"), make("span"));
    this.out = make("button", { type: "button", class: "icon-button", "data-do": "drop", on: { click: out } }, icon("close"));
    this.row = make("div", { class: "row" }, make("span", { class: "with-icon" }, icon("image"), this.name), this.pick, this.out, this.input);
    this.bad = make("p", { class: "hint", role: "alert" }, icon("warning"), make("span"));
    this.frame = make("h3", { id: frame, w: "media.frame" });
    this.fill = choice([[false, make("span", { w: "media.fit" })], [true, make("span", { w: "media.fill" })]], (fill) => this.fit(fill), { class: "seg words", "aria-labelledby": frame });
    this.zone = make("button", { type: "button", class: "card zone", on: { click: () => this.open(), dragover: (e) => this.over(e), dragleave: () => this.over(), drop: (e) => { e.preventDefault(); this.over(); this.take(e.dataTransfer.files[0]); } } },
      icon("image"), make("strong", { w: "drop" }), make("span", { class: "help", w: "formats" }));
  }

  open() { this.input.click(); }
  over(e) { if (e) e.preventDefault(); this.zone.toggleAttribute("data-over", !!e); }
  async take(file) { if (await this.ctx.choose(file)) this.ready(); }
  async fit(fill) { if (await this.ctx.prepare({ fill })) this.ready(); }

  update({ prepared, pending, busy, ok, message }) {
    const { ctx } = this;
    this.name.textContent = prepared ? prepared.name : ctx.t("media.nothing");
    this.pick.lastChild.textContent = ctx.t(prepared ? "media.change" : "media.choose");
    this.pick.setAttribute("aria-disabled", busy);
    this.out.hidden = !pending;
    for (const name of ["aria-label", "title"]) this.out.setAttribute(name, ctx.t("pending.remove"));
    const bad = ok === false ? message : "";
    this.bad.hidden = !bad;
    this.bad.lastChild.textContent = bad;
    if (prepared) this.fill.show(prepared.options.fill);
  }
}

const FROM = ["theme", "file", "kept"];

/* Where a part of the screen comes from: the theme of the draft, the user's file, or what the keyboard has already. The
   panel says which ones make sense (state.sources) and which one it is (state.source). */
export class Source {
  constructor(ctx, file) {
    Object.assign(this, { ctx, file, now: "kept" });
    this.choice = choice(FROM.map((from) => [from, make("span", { w: "media.from." + from })]), (from) => this.pick(from), { class: "seg words", "t-label": "media.from" });
    this.el = this.choice.el;
  }

  /* The file that was chosen before is still there: it is taken again. None yet: the browser asks for one. */
  pick(from) {
    if (from !== "file" || this.ready) return this.ctx.screen.change({ [this.ctx.def.id]: from });
    this.choice.show(this.now);
    this.file.open();
  }

  update({ source, sources, prepared }) {
    this.now = source;
    this.ready = !!prepared;
    this.choice.offer(sources);
    this.choice.show(source);
  }
}
