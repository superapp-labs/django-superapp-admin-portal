/* The theme's list page and data table (ui/admin/change_list.html, results.html; DESIGN_SYSTEM.md §10).
 * - elDataList (the list page, $root): counts the ticked rows (the bulk bar takes the toolbar's place while any
 *   is ticked; "Select all 844" ticks the other pages too: Django's select_across), the header box ticks the
 *   page, Esc or "Clear" unticks; while htmx fetches the results (search, a view, a chip, sorting, a page) the
 *   rows turn into skeleton bars after 150 ms; a failed fetch shows the banner with "Try again".
 * - elChipMenu: a filter chip's menu (elMenu), whose last entry opens the Filter sheet.
 * - elNotice: a notice × hides; a cookie keeps it hidden on the next visits (the server leaves it out).
 * - Tables that scroll sideways ([data-dt-scroll]) show a soft shadow on the side that has more
 *   (--dt-more-start / --dt-more-end); a table that fits gets `is-fit` (no scroll box, so its header can stick
 *   under the top bar). */
import { menu } from "./menu.js";

const ROW_BOX = "input.action-select";
const SKELETON_AFTER_MS = 150;
const RESULTS = "ui-results";

function isResults(event) {
  return event.detail?.target?.id === RESULTS;
}

export function dataList() {
  let root = null; // not reactive data: Alpine would wrap the element
  let timer = 0;
  return {
    count: 0,
    allOnPage: false,
    across: false,
    failed: false,
    retryUrl: "",
    get label() {
      if (this.across) return root?.dataset.allSelected || "";
      return `${this.count} ${root?.dataset.selected || ""}`;
    },
    init() {
      root = this.$root;
      root.addEventListener("change", (event) => {
        const box = event.target;
        if (box.id === "action-toggle") {
          root.querySelectorAll(ROW_BOX).forEach((row) => {
            row.checked = box.checked;
          });
        }
        if (box.matches("#action-toggle, " + ROW_BOX)) this.update();
      });
      root.addEventListener("htmx:beforeRequest", (event) => {
        if (!isResults(event)) return;
        this.failed = false;
        clearTimeout(timer);
        const target = event.detail.target;
        timer = setTimeout(() => {
          target.classList.add("is-loading");
          target.setAttribute("aria-busy", "true");
        }, SKELETON_AFTER_MS);
      });
      root.addEventListener("htmx:afterRequest", (event) => {
        if (!isResults(event)) return;
        clearTimeout(timer);
        event.detail.target.classList.remove("is-loading");
        event.detail.target.removeAttribute("aria-busy");
      });
      const failed = (event) => {
        if (!isResults(event)) return;
        this.retryUrl = event.detail.pathInfo?.finalRequestPath || event.detail.pathInfo?.requestPath || "";
        this.failed = true;
      };
      root.addEventListener("htmx:responseError", failed);
      root.addEventListener("htmx:sendError", failed);
      root.addEventListener("htmx:afterSettle", () => this.update());
      this.update();
    },
    update() {
      const boxes = [...root.querySelectorAll(ROW_BOX)];
      this.count = boxes.filter((box) => box.checked).length;
      this.allOnPage = boxes.length > 0 && this.count === boxes.length;
      if (!this.allOnPage) this.across = false;
      boxes.forEach((box) => box.closest("tr")?.classList.toggle("sel", box.checked));
      root.querySelector("#result_list")?.classList.toggle("has-sel", this.count > 0);
      const toggle = root.querySelector("#action-toggle");
      if (toggle) {
        toggle.checked = this.allOnPage;
        toggle.indeterminate = this.count > 0 && !this.allOnPage;
      }
    },
    selectAcross() {
      this.across = true;
    },
    clear() {
      if (!this.count) return;
      root.querySelectorAll(ROW_BOX + ", #action-toggle").forEach((box) => {
        box.checked = false;
      });
      this.across = false;
      this.update();
    },
    retry() {
      if (!window.htmx || !this.retryUrl) return;
      window.htmx.ajax("GET", this.retryUrl, { target: `#${RESULTS}`, swap: "outerHTML" });
    },
  };
}

export function chipMenu() {
  return {
    ...menu(),
    openSheet() {
      this.close();
      this.filterOpen = true;
    },
  };
}

export function notice() {
  return {
    shown: true,
    dismiss() {
      const key = this.$root.dataset.notice;
      this.shown = false;
      if (key) document.cookie = `ui-dismissed-${encodeURIComponent(key)}=1; path=/; max-age=31536000; samesite=lax`;
    },
  };
}

function edges(scroller) {
  const table = scroller.firstElementChild;
  if (!table) return;
  const fits = table.offsetWidth <= scroller.clientWidth + 1;
  scroller.classList.toggle("is-fit", fits);
  const start = fits ? 0 : Math.min(1, scroller.scrollLeft / 24);
  const end = fits ? 0 : Math.min(1, (scroller.scrollWidth - scroller.clientWidth - scroller.scrollLeft) / 24);
  scroller.style.setProperty("--dt-more-start", String(start));
  scroller.style.setProperty("--dt-more-end", String(Math.max(0, end)));
}

export function initTableEdges() {
  const watched = new WeakSet();
  const resized = new ResizeObserver((entries) => {
    entries.forEach((entry) => edges(entry.target.closest("[data-dt-scroll]") || entry.target));
  });
  const scan = () => {
    document.querySelectorAll("[data-dt-scroll]").forEach((scroller) => {
      if (!watched.has(scroller)) {
        watched.add(scroller);
        resized.observe(scroller);
        if (scroller.firstElementChild) resized.observe(scroller.firstElementChild);
      }
      edges(scroller);
    });
  };
  let frame = 0;
  document.addEventListener(
    "scroll",
    (event) => {
      const scroller = event.target instanceof Element ? event.target : null;
      if (!scroller?.matches("[data-dt-scroll]") || frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        edges(scroller);
      });
    },
    { capture: true, passive: true },
  );
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", scan);
  else scan();
  document.addEventListener("htmx:afterSettle", scan);
}
