// SPDX-License-Identifier: MIT
/* The standby clock: what the keyboard says of it, its settings (they are sent with the theme), its pictures as they
   will be written, and the buttons that show it at once. Nothing is shown on a keyboard without the clock firmware. */

const NIGHTS = [[21, 7], [22, 7], [23, 7], [0, 7], [0, 0]];      // dark from, to; the same hour twice: never
const CSS = `#clock-card { max-width: 480px; margin-top: 14px; }
  #clock-opts { display: grid; gap: 8px; margin: 0 0 12px 28px; }
  #clock-opts label { display: flex; align-items: center; justify-content: space-between; gap: 12px; font-size: 14px; }
  #clock-pics { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 14px; }`;

let ctx, data = null, item = null;
const $ = {};

export function mount(el, context) {
  ctx = context;
  el.innerHTML = `<style>${CSS}</style><div class="card hidden" id="clock-card">
    <h2 data-w="title"></h2><p class="note" id="clock-state"></p>
    <div class="hidden" id="clock-row">
      <label class="check"><input type="checkbox" id="theme-clock"><span data-w="on"></span></label>
      <div id="clock-opts">
        <label><span data-w="idle_s"></span><select id="clock-idle"></select></label>
        <label><span data-w="off_s"></span><select id="clock-off"></select></label>
        <label><span data-w="night"></span><select id="clock-night"></select></label>
      </div>
      <div class="dirty" id="clock-waiting"></div>
    </div>
    <div class="hidden" id="clock-pics">
      <div><div class="screen" id="clock-day"></div><p class="note" data-w="picture.day"></p></div>
      <div><div class="screen" id="clock-dark"></div><p class="note" data-w="picture.night"></p></div>
    </div>
    <div class="actions">${ctx.def.actions.map((a) => `<button type="button" class="btn ghost" data-ck="${a}" data-w="act.${a}"></button>`).join("")}</div>
    <div class="why" id="clock-why"></div></div>`;
  for (const id of ["card", "state", "row", "opts", "idle", "off", "night", "waiting", "pics", "day", "dark", "why"]) $[id] = el.querySelector("#clock-" + id);
  $.on = el.querySelector("#theme-clock");
  $.buttons = [...el.querySelectorAll("[data-ck]")];
  const change = (more) => ctx.draft(Object.assign({}, data, more));
  $.on.addEventListener("change", () => change({ on: $.on.checked }));
  $.idle.addEventListener("change", () => change({ idle_s: Number($.idle.value) }));
  $.off.addEventListener("change", () => change({ off_s: Number($.off.value) }));
  $.night.addEventListener("change", () => { const [a, b] = $.night.value.split("-").map(Number); change({ night_on: a, night_off: b }); });
  $.buttons.forEach((b) => b.addEventListener("click", () => ctx.act(b.dataset.ck)));
}

/* The choices of a list, with the keyboard's own when another program set something else. */
function choices(select, list, value, label) {
  const all = list.includes(value) ? list : list.concat(value);
  select.replaceChildren(...all.map((v) => new Option(label(v), v)));
  select.value = String(value);
}

const time = (s) => (s === 0 ? ctx.t("never") : s < 60 ? ctx.t("s", { n: s }) : ctx.t("min", { n: Math.round(s / 6) / 10 }));

async function pictures(theme) {
  if (!theme || !theme.ready || theme.item === item) return;
  item = theme.item;
  for (const [name, box] of [["day", $.day], ["night", $.dark]]) {
    try {
      const img = document.createElement("img");
      img.alt = "";
      img.src = await ctx.picture(name);
      img.onload = () => URL.revokeObjectURL(img.src);
      if (theme.item === item) box.replaceChildren(img);
    } catch (e) { item = null; }                       // another theme was chosen meanwhile
  }
}

export function update(s) {
  const here = !!s.live;                                 // the clock firmware answered
  $.card.classList.toggle("hidden", !here);
  if (!here) return;
  data = s.data;
  $.state.textContent = !s.live.resource ? ctx.t("none") : s.live.time ? ctx.t("at", { time: s.live.time.slice(0, 5) }) : ctx.t("unset");
  $.row.classList.toggle("hidden", !(s.theme && s.theme.has));
  $.on.checked = data.on;
  $.opts.classList.toggle("hidden", !data.on);
  choices($.idle, ctx.def.settings.idle_s.offer, data.idle_s, time);
  choices($.off, ctx.def.settings.off_s.offer, data.off_s, time);
  choices($.night, NIGHTS.map((n) => n.join("-")), data.night_on + "-" + data.night_off, (v) => {
    const [a, b] = v.split("-");
    return a === b ? ctx.t("never") : ctx.t("hours", { a, b });
  });
  $.waiting.textContent = s.pending ? ctx.t("waiting") : "";
  $.pics.classList.toggle("hidden", !(s.theme && s.theme.ready));
  pictures(s.theme);
  $.buttons.forEach((b) => { b.disabled = !s.ready || (b.dataset.ck !== "sync" && !s.live.resource); });
  $.why.textContent = s.ok === false ? s.message : "";
}
