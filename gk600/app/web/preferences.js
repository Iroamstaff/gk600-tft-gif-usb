// SPDX-License-Identifier: MIT
/* preferences.js - the last destination. On the left, the settings the keyboard keeps: one form for each feature of the
   group "keyboard", sent when the user says so. On the right, what belongs to this PC: it is applied at once, and never
   waits. The panel's own things (repair, log, versions) are still in the older interface. */

import { button, choice, fact, icon, later, make, note, tabs } from "/app/dom.js";
import { LAYOUTS } from "/app/editor.js";
import { nameOf } from "/app/keyboard.js";

const TABS = [["keyboard", "prefs.title"], ["maintenance", "prefs.maintenance"], ["about", "prefs.about"]];

export class Preferences {
  constructor(app) {
    this.app = app; this.tab = "keyboard";
    this.features = app.features.list.filter((def) => def.group === "keyboard");
    this.tabs = tabs(TABS, (id) => app.go(["settings", id]), { label: "nav.settings", panel: "prefs" });
    this.clock = make("button", { type: "button", class: "link", on: { click: () => app.go(["editor", "screen", "clock"]) } }, icon("clock"), make("span", { t: "prefs.clock" }), icon("next"));
    this.places = this.features.map((def) => make("div", { class: "stack", "data-feature": def.id }));
    this.panels = {
      keyboard: make("div", { class: "stack" }, this.places, this.clock),
      maintenance: make("section", { class: "card" }, make("h2", { t: "prefs.maintenance" }), later("later.maintenance")),
      about: make("section", { class: "card" }, make("h2", {}, "GK600 Panel"), make("p", { class: "lead", t: "about.what" }),
        make("p", { class: "lead", t: "about.now" }), later("later.about")),
    };
    this.panel = make("div", { id: "prefs", role: "tabpanel" }, Object.values(this.panels));
    this.scene = make("section", { class: "scene" }, make("h1", { t: "nav.settings" }), this.tabs.el, this.panel);

    this.lang = choice([["fr", "Français"], ["en", "English"]], (v) => app.setLang(v), { class: "seg words", "t-label": "prefs.language" });
    this.layout = choice(LAYOUTS, (v) => app.setLayout(v), { class: "seg words", "t-label": "prefs.layout" });
    this.count = make("p", { class: "help" });
    this.unsaved = note("warning", { t: "prefs.unsaved" });
    this.device = { model: make("h2"), ids: make("p", { class: "measure" }), panel: make("span", { class: "measure" }, app.version), reference: make("span") };
    this.allowed = make("div", { class: "stack" }, note("lock", { t: "risk.active" }), button("risk.clear", () => app.relock(), { cls: "wide", attrs: { "data-do": "relock" } }));
    this.foot = make("div", { class: "foot" });
    this.sides = {
      keyboard: make("div", { class: "stack" }, make("p", { class: "eyebrow", t: "prefs.pc" }), make("h2", { t: "prefs.interface" }), make("p", { class: "lead", t: "prefs.local" }), make("hr"),
        make("h3", { t: "prefs.language" }), this.lang.el, make("h3", { t: "prefs.layout" }), this.layout.el, this.count, note("info", { t: "prefs.layoutHint" }), this.unsaved),
      device: make("div", { class: "stack" }, make("p", { class: "eyebrow", t: "prefs.device" }), this.device.model, this.device.ids, make("hr"),
        fact("prefs.reference", this.device.reference), fact("prefs.panel", this.device.panel), this.allowed),
    };
    this.side = make("aside", { class: "inspector", "t-label": "nav.inspector" }, make("div", { class: "panel" }, Object.values(this.sides)), this.foot);
    this.el = make("div", { class: "place" }, this.scene, this.side);
  }

  /* One form: its buttons are at the bottom of the inspector. Several: each one keeps its own, nobody has to guess. */
  async mount() {
    for (const [i, def] of this.features.entries()) await this.app.features.mount(def.id, this.places[i], { ask: this.app.ask, foot: this.places.length === 1 ? this.foot : null });
  }

  enter([tab]) { if (TABS.some(([id]) => id === tab)) this.tab = tab; this.update(); }

  update() {
    const { app } = this, { status } = app, kb = status && status.keyboard, mine = this.tab === "keyboard";
    this.tabs.show(this.tab);
    this.tabs.wait("keyboard", app.waitsIn("settings", "keyboard"));
    for (const [id] of TABS) this.panels[id].hidden = id !== this.tab;
    this.panel.setAttribute("aria-labelledby", "prefs-" + this.tab);
    this.sides.keyboard.hidden = !mine;
    this.foot.hidden = !mine || !this.foot.firstChild;
    this.sides.device.hidden = mine;
    this.clock.hidden = !app.has("clock");
    this.lang.show(app.lang);
    this.layout.show(app.layout);
    this.count.textContent = app.catalogue ? app.t("prefs.keys." + app.layout, { n: app.catalogue.layouts[app.layout === "fr" ? "iso" : "ansi"].length }) : "";
    this.unsaved.hidden = app.kept;
    this.device.model.textContent = nameOf(kb, app);
    this.device.ids.textContent = kb ? `${kb.vid}:${kb.pid} / ${kb.firmware}` : "";
    this.allowed.hidden = !(kb && kb.risk) || app.busy;
    this.device.reference.textContent = app.t({ full: "prefs.full", menus: "prefs.partial" }[status && status.reference] || "prefs.noReference");
  }
}
