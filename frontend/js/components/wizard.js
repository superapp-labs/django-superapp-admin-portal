/* Status wizards (ui/wizard.py, templates/ui/wizard/; DESIGN_SYSTEM.md §9 "Wizard") and the pending toast.
 *
 * initWizards():
 * - A wizard's step posts itself (htmx): a step with errors comes back as 422 and is swapped in; the focus goes to
 *   its first error, else (a new step) to its first field. The pressed Next / Confirm shows its spinner meanwhile.
 * - Until the containers (R1: js/components/containers.js) are on the page, a link marked data-ui-drawer opens in
 *   Unfold's modal styled as a right drawer (385 px, 730 px with a summary column): the request carries
 *   X-UI-Container: drawer and gets the drawer's body. ✕ and Cancel ([data-ui-close]) ask first when the step was
 *   changed (confirmLeave); "ui:saved" (204 + HX-Trigger) closes it and draws the record page again
 *   (#ui-detail, its partial). Closing the modal empties it, so a closed wizard never counts as unsaved changes.
 * - A form or button marked data-ui-pending="Duplicating…" shows that pending toast (a spinner, it stays) while its
 *   POST loads the next page. */
import { closeModal, openModal } from "./common.js";
import { confirmLeave } from "./dirty_form.js";

const WIZARD = "[data-ui-wizard]";

function focusStep(form) {
  const error = form.querySelector("[aria-invalid='true'], .el-field-bad :is(input, select, textarea)");
  const target = error || form.querySelector(".el-wizard-fields :is(input:not([type=hidden]), select, textarea)");
  target?.focus({ preventScroll: true });
}

function pendingToast(text) {
  const region = document.getElementById("ui-toasts");
  if (!region || !text) return;
  const toast = document.createElement("div");
  toast.className = "el-toast el-toast-pending";
  toast.setAttribute("role", "status");
  toast.setAttribute("data-ui-toast", "");
  toast.setAttribute("data-ui-toast-stay", "");
  const spinner = document.createElement("span");
  spinner.className = "el-spinner";
  spinner.setAttribute("aria-hidden", "true");
  const words = document.createElement("span");
  words.textContent = text;
  toast.append(spinner, words);
  region.append(toast);
}

function wizardInModal() {
  return document.getElementById("modal-content")?.querySelector(WIZARD) || null;
}

function containersReady() {
  // R1's containers mark the page once they handle data-ui-drawer themselves.
  return document.documentElement.hasAttribute("data-ui-containers");
}

function openDrawer(url) {
  if (!window.htmx) {
    window.location.assign(url);
    return;
  }
  window.htmx
    .ajax("GET", url, { target: "#modal-content", swap: "innerHTML", headers: { "X-UI-Container": "drawer" } })
    .then(openModal);
}

function redrawRecord() {
  const detail = document.getElementById("ui-detail");
  if (detail && window.htmx) {
    window.htmx.ajax("GET", window.location.pathname + window.location.search, { target: "#ui-detail", swap: "outerHTML" });
  } else {
    window.location.reload();
  }
}

export function initWizards() {
  document.addEventListener("htmx:beforeSwap", (event) => {
    if (!event.detail.elt?.matches?.(WIZARD) || event.detail.xhr?.status !== 422) return;
    event.detail.shouldSwap = true;
    event.detail.isError = false;
  });
  document.addEventListener("htmx:beforeRequest", (event) => {
    if (!event.detail.elt?.matches?.(WIZARD)) return;
    const pressed = event.detail.requestConfig?.triggeringEvent?.submitter;
    if (pressed?.matches("[data-wizard-primary]")) pressed.setAttribute("aria-busy", "true");
  });
  document.addEventListener("htmx:afterSettle", (event) => {
    const form = event.detail.elt?.matches?.(WIZARD) ? event.detail.elt : event.detail.target?.querySelector?.(WIZARD);
    if (form?.isConnected) requestAnimationFrame(() => focusStep(form));
    if (event.detail.target?.id === "modal-content" && wizardInModal()) focusStep(wizardInModal());
  });

  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[data-ui-drawer]");
    if (!link || event.defaultPrevented || containersReady()) return;
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    openDrawer(link.href);
  });
  document.addEventListener("click", (event) => {
    const close = event.target.closest?.("[data-ui-close]");
    const box = document.getElementById("modal-content");
    if (!close || !box?.contains(close)) return;
    confirmLeave(box).then((leave) => {
      if (leave) closeModal();
    });
  });
  document.body.addEventListener("ui:saved", () => {
    if (!wizardInModal()) return;
    closeModal();
    redrawRecord();
  });
  // A closed modal holds no wizard: its changes are gone with it (and the page's leave guard doesn't count them).
  const wrap = document.querySelector(".el-modal-wrap");
  if (wrap) {
    new MutationObserver(() => {
      if (wrap.style.display === "none" && wizardInModal()) document.getElementById("modal-content").replaceChildren();
    }).observe(wrap, { attributes: true, attributeFilter: ["style"] });
  }

  document.addEventListener("submit", (event) => {
    const form = event.target;
    const marked = event.submitter?.closest("[data-ui-pending]") || form.closest?.("[data-ui-pending]");
    if (marked && !event.defaultPrevented) pendingToast(marked.dataset.uiPending);
  });
}
