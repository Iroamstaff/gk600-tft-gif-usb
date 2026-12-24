// SPDX-License-Identifier: MIT
/* Demonstration, for the tests only: a view of its own. */
let ctx, data, box, said;
export function mount(el, c) {
  ctx = c;
  el.innerHTML = '<label class="check"><input type="checkbox" id="badge-on"><span data-w="on"></span></label><p class="note" id="badge-said"></p>';
  box = el.querySelector("#badge-on"); said = el.querySelector("#badge-said");
  box.addEventListener("change", () => ctx.draft(Object.assign({}, data, { on: box.checked })));
}
export function update(state) {
  data = state.data;
  box.checked = data.on;
  said.textContent = state.status + " " + state.pending;
}
