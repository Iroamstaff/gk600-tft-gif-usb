// SPDX-License-Identifier: MIT
/* risk.js - the warning before a keyboard nobody tried, or before a write that may damage its screen or take its own
   pictures away for good (rule S2). The user types the word shown: the panel then lifts its lock (/api/risk), and nothing
   else. What was about to be sent waits for another click. What there is to accept comes from the panel: there is no list
   of keyboards here. The word that is typed is kept nowhere. */

import { button, icon, lock, make, newId, weave } from "/app/dom.js";
import { nameOf } from "/app/keyboard.js";

/* What the user still has to accept: { scope: "all" (to use the keyboard at all) or "screen" (to write its screen),
   level: "risk" or "replace" }, or null. */
export function missing(status, screen) {
  const kb = status && status.keyboard;
  if (!kb) return null;
  const { settings, theme } = status.features;
  if (kb.needs.all && settings.locked) return { scope: "all", level: kb.needs.all };
  return screen && kb.needs.screen && theme.locked ? { scope: "screen", level: theme.locked } : null;
}

const SAYS = { all: ["risk.allTitle", "risk.all", "risk.access"], risk: ["risk.title", "risk.text", "risk.write"], replace: ["risk.replaceTitle", "risk.replaceText", "risk.write"] };

export class Warning {
  /* what: the parts of the screen the write is about, in words. answer: a promise, true once the lock is lifted. */
  constructor(app, { scope, level }, what) {
    const { keyboard } = app.status, [title, text, eyebrow] = SAYS[scope === "all" ? "all" : level], [head, about, ask] = [newId("risk"), newId("risk"), newId("risk")];
    Object.assign(this, { app, key: keyboard.key, plug: keyboard.plug, word: app.t("risk.word." + level), busy: false });
    this.input = make("input", { type: "text", id: ask, class: "field", autocomplete: "off", autocapitalize: "off", autocorrect: "off", spellcheck: "false", "aria-describedby": about,
      on: { input: () => this.update(), keydown: (e) => { if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); this.unlock(); } } } });
    this.wrong = make("p", { class: "hint", role: "alert", hidden: true }, icon("warning"), make("span"));
    this.go = button("risk.unlock", () => this.unlock(), { pic: "lock", attrs: { "data-do": "unlock" } });
    this.el = make("dialog", { class: "dialog risk", "aria-labelledby": head, "aria-describedby": about },
      make("header", { class: "head" }, make("span", { class: "tile" }, icon("warning")),
        make("div", {}, make("p", { class: "eyebrow", t: eyebrow }), make("h2", { id: head, t: title })),
        make("button", { type: "button", class: "icon-button", "t-label": "nav.close", on: { click: () => this.close(false) } }, icon("close"))),
      make("div", { class: "card about" }, make("div", { class: "row" }, make("strong", {}, nameOf(keyboard, app)), make("span", { class: "measure" }, `${keyboard.vid}:${keyboard.pid} / ${keyboard.firmware}`)), what && make("p", {}, what)),
      make("p", { id: about, t: text }),
      make("label", { for: ask }, ...weave(app.t("risk.enter"), { word: make("strong", {}, this.word) })), this.input, this.wrong, make("p", { class: "help", t: "risk.scope" }),
      make("div", { class: "actions" }, button("nav.cancel", () => this.close(false), { attrs: { "data-do": "no" } }), this.go));
    this.answer = new Promise((done) => this.el.addEventListener("close", () => { this.input.value = ""; this.el.remove(); done(this.el.returnValue === "yes"); }));
    document.body.append(this.el);
    app.fill(this.el);
    this.update();
    this.el.showModal();
    this.input.focus();
  }

  get matches() { return this.input.value.trim().toUpperCase() === this.word; }
  update() { this.wrong.hidden = true; lock(this.go, !this.matches || this.busy); this.go.classList.toggle("main", this.matches); }
  close(yes) { this.el.close(yes ? "yes" : "no"); }

  /* Is it still about the keyboard on the cable? */
  fits(kb) { return !!kb && kb.key === this.key && kb.plug === this.plug; }

  async unlock() {
    if (this.busy || !this.matches) return;
    const { app } = this, word = this.input.value;
    this.input.value = "";                                 // whatever happens next
    if (!this.fits(app.status.keyboard)) return this.close(false);
    this.busy = true;
    this.update();
    try {
      await app.panel.post("/api/risk", { key: this.key, word });
      await app.now();                                     // the locks, as the panel says they are now
      this.close(this.fits(app.status.keyboard));
    } catch (e) {
      this.busy = false;
      if (e.key === "risk_changed") { app.now(); return this.close(false); }
      this.update();
      this.wrong.hidden = false;
      this.wrong.lastChild.textContent = app.sentence(e.key);
      this.input.focus();
    }
  }
}
