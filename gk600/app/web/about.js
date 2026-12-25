// SPDX-License-Identifier: MIT
/* about.js - the last tab of the settings (board 24). Three versions that are not the same thing: the panel's own code, the release it
   comes from, and the firmware of the keyboard, which the panel never changes. What the last release brought, until the user has read
   it. On the right, the notices about newer versions: the panel asks GitHub at most once a day, and only if the user leaves it on. The
   page itself asks nothing: every address here opens in another window, when it is clicked. */

import { away, button, chip, fact, icon, later, logo, make, note, tick } from "/app/dom.js";

export class About {
  constructor(app) {
    this.app = app; this.asking = false; this.busy = false;
    const measure = () => make("span", { class: "measure" }), out = (word, path) => away(word, app.repo + path, { cls: "way", attrs: { "data-way": word } });
    this.version = measure(); this.release = measure(); this.firmware = measure();
    this.newsTitle = make("h2"); this.list = make("ul");
    this.news = make("section", { class: "card", "data-role": "news", hidden: true }, this.newsTitle, this.list,
      make("div", { class: "actions" }, this.newsAll = away("news.all", "", { cls: "btn small" }), button("news.seen", () => this.seen(), { pic: "check", cls: "small", attrs: { "data-do": "seen" } })));
    this.scene = make("div", { class: "stack" }, this.news,
      make("section", { class: "card" }, make("header", { class: "row" }, make("span", { class: "tile" }, logo()), make("div", { class: "what" }, make("h2", {}, "GK600 Panel"), make("p", { class: "help", t: "about.local" })), chip({ t: "about.community" })),
        make("p", { class: "lead", t: "about.what" }), make("hr"),
        make("div", {}, fact("about.panel", this.version), fact("about.release", this.release), fact("about.firmware", this.firmware)), make("p", { class: "help", t: "about.independent" })),
      make("section", { class: "card" }, make("h2", {}, icon("file"), make("span", { t: "about.docs" })), make("div", { class: "ways" }, out("about.code", ""), this.guides = out("about.guides", ""), out("about.licences", "/blob/main/LICENSE-docs.md")),
        make("p", { class: "help", t: "about.credits" })),
      make("section", { class: "card" }, later("about.now")));

    this.show = tick((on) => this.ask({ enabled: on }), make("strong", { t: "update.show" }), { cls: "switch" });
    this.show.input.dataset.do = "notices";
    this.head = make("strong"); this.text = make("p"); this.mark = icon("info");
    this.box = make("div", { class: "alert", "data-role": "update", role: "status" }, this.mark, make("div", {}, this.head, this.text));
    this.open = away("update.open", "", { cls: "btn wide", attrs: { "data-do": "open" } });
    this.dismiss = button("update.dismiss", () => this.ask({ dismiss: app.status.update.tag }), { pic: "close", cls: "wide quiet", attrs: { "data-do": "dismiss" } });
    this.side = make("div", { class: "stack" }, make("p", { class: "eyebrow", t: "update.eyebrow" }), make("h2", { t: "update.title" }), make("hr"), this.show.el, make("p", { class: "lead", t: "update.how" }), this.box, this.open, this.dismiss,
      away("update.all", app.repo + "/releases", { cls: "btn wide", attrs: { "data-do": "releases" } }));
    this.foot = make("div", { class: "foot calm" }, note("lock", { t: "update.firmware" }), button("nav.back", () => app.go(["editor"]), { pic: "back", cls: "wide", attrs: { "data-do": "editor" } }));
  }

  /* The switch, or "not this one": the panel keeps it, and says what there is to show now. */
  async ask(what) {
    const { app } = this;
    this.asking = true;
    try { app.status.update = (await app.panel.post("/api/update", what)).update; } catch (e) { app.say(app.sentence(e.key)); }
    this.asking = false;
    if ("dismiss" in what) this.show.input.focus();        // the button that was used is gone
    app.paint();
  }

  async seen() {
    const { app } = this;
    try { await app.panel.post("/api/news/seen"); app.status.news = null; } catch (e) { app.say(app.sentence(e.key)); }
    app.paint();
    if (this.news.hidden) document.getElementById("prefs-about").focus();      // the button that was used is gone
  }

  update() {
    const { app } = this, { status, news } = app, t = (k, p) => app.t(k, p);
    if (!status) return;
    const { enabled, available, current, tag, url } = status.update, kb = status.keyboard;
    this.version.textContent = status.version;
    this.release.textContent = current;
    this.firmware.textContent = kb ? kb.firmware : t("nav.noUsb");
    this.guides.href = `${app.repo}/blob/main/README${app.lang === "fr" ? ".fr" : ""}.md`;

    this.news.hidden = !status.news;
    if (status.news && this.told !== status.news + app.lang) {
      this.told = status.news + app.lang;
      this.newsTitle.textContent = t("news.title", { v: status.news });
      this.newsAll.href = `${app.repo}/releases/tag/${encodeURIComponent(status.news)}`;
      this.list.replaceChildren(...(news.release === status.news ? news[app.lang] : []).map((line) => make("li", {}, line)));
    }

    if (!this.asking) this.show.input.checked = enabled;
    const [pic, head, text] = !enabled ? ["info", "update.off", "update.offText"] : available ? ["receive", "update.new", "update.newText"] : tag ? ["info", "update.skipped", "update.skippedText"] : ["info", "update.none", "update.noneText"];
    if (this.sign === [head, tag, app.lang].join()) return;
    this.sign = [head, tag, app.lang].join();
    this.box.firstChild.replaceWith(icon(pic));
    this.head.textContent = t(head, { tag }); this.text.textContent = t(text, { current });
    this.open.hidden = this.dismiss.hidden = !available;
    if (available) this.open.href = url;
  }
}
