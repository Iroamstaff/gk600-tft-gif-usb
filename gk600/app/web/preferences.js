// SPDX-License-Identifier: MIT
/* preferences.js - the last destination, and its three tabs. The first one is here: on the left, the settings the keyboard
   keeps, one form for each feature of the group "keyboard", sent when the user says so; on the right, what belongs to this PC: it
   is applied at once, and never waits. The two others are about the panel itself: maintenance.js and about.js. */

import { About } from "/app/about.js";
import { choice, icon, make, note, ring, tabs } from "/app/dom.js";
import { LAYOUTS } from "/app/editor.js";
import { Maintenance } from "/app/maintenance.js";

const TABS = [["keyboard", "prefs.title"], ["maintenance", "prefs.maintenance"], ["about", "prefs.about"]];

export class Preferences {
  constructor(app) {
    this.app = app; this.tab = "keyboard";
    this.features = app.features.list.filter((def) => def.group === "keyboard");
    this.tabs = tabs(TABS, (id) => app.go(["settings", id]), { label: "nav.settings", panel: "prefs" });
    this.tabs.get("about").append(this.newer = ring());
    this.clock = make("button", { type: "button", class: "link", on: { click: () => app.go(["editor", "screen", "clock"]) } }, icon("clock"), make("span", { t: "prefs.clock" }), icon("next"));
    this.places = this.features.map((def) => make("div", { class: "stack", "data-feature": def.id }));
    this.others = { maintenance: new Maintenance(app), about: new About(app) };          // each one: what is on the left (scene), on the right (side), and under it (foot)
    const { maintenance, about } = this.others;
    this.panels = { keyboard: make("div", { class: "stack" }, this.places, this.clock), maintenance: maintenance.scene, about: about.scene };
    this.panel = make("div", { id: "prefs", role: "tabpanel" }, Object.values(this.panels));
    this.scene = make("section", { class: "scene settings" }, make("h1", { t: "nav.settings" }), this.tabs.el, this.panel);

    this.lang = choice([["fr", "Français"], ["en", "English"]], (v) => app.setLang(v), { class: "seg words", "t-label": "prefs.language" });
    this.layout = choice(LAYOUTS, (v) => app.setLayout(v), { class: "seg words", "t-label": "prefs.layout" });
    this.count = make("p", { class: "help" });
    this.unsaved = note("warning", { t: "prefs.unsaved" });
    this.foot = make("div", { class: "foot" });
    this.sides = {
      keyboard: make("div", { class: "stack" }, make("p", { class: "eyebrow", t: "prefs.pc" }), make("h2", { t: "prefs.interface" }), make("p", { class: "lead", t: "prefs.local" }), make("hr"),
        make("h3", { t: "prefs.language" }), this.lang.el, make("h3", { t: "prefs.layout" }), this.layout.el, this.count, note("info", { t: "prefs.layoutHint" }), this.unsaved),
      maintenance: maintenance.side, about: about.side,
    };
    this.feet = { keyboard: this.foot, maintenance: maintenance.foot, about: about.foot };
    this.side = make("aside", { class: "inspector", "t-label": "nav.inspector" }, make("div", { class: "panel" }, Object.values(this.sides)), Object.values(this.feet));
    this.el = make("div", { class: "place" }, this.scene, this.side);
  }

  /* One form: its buttons are at the bottom of the inspector. Several: each one keeps its own, nobody has to guess. */
  async mount() {
    for (const [i, def] of this.features.entries()) await this.app.features.mount(def.id, this.places[i], { ask: this.app.ask, foot: this.places.length === 1 ? this.foot : null });
  }

  enter([tab]) {
    if (TABS.some(([id]) => id === tab)) this.tab = tab; else this.app.address(["settings", this.tab]);
    this.update();
    const other = this.others[this.tab];
    if (other && other.enter) other.enter();
  }

  update() {
    const { app } = this, other = this.others[this.tab];
    this.tabs.show(this.tab);
    this.tabs.wait("keyboard", app.waitsIn("settings", "keyboard"));
    this.newer.hidden = !(app.status && app.status.update.available);
    for (const [id] of TABS) this.panels[id].hidden = this.sides[id].hidden = this.feet[id].hidden = id !== this.tab;
    if (!this.foot.firstChild) this.foot.hidden = true;
    this.panel.setAttribute("aria-labelledby", "prefs-" + this.tab);
    if (other) { other.update(); return; }
    this.clock.hidden = !app.has("clock");
    this.lang.show(app.lang);
    this.layout.show(app.layout);
    this.count.textContent = app.catalogue ? app.t("prefs.keys." + app.layout, { n: app.catalogue.layouts[app.layout === "fr" ? "iso" : "ansi"].length }) : "";
    this.unsaved.hidden = app.kept;
  }
}
