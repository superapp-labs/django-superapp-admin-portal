/* Settings pages (settings_groups/templates/admin_portal/settings_groups/; DESIGN_SYSTEM.md §15).
 *
 * elSettingsSearch: the index's search filters its cards while typing (each card's data-search holds its words, in
 * lower case); a heading whose cards are all hidden hides too, and "No settings match your search." shows when none
 * is left. Without scripts the search is a GET the server filters by.
 *
 * elSettingsForm: a settings page's form says "Unsaved changes" beside its Save once something was changed. */
export function settingsSearch() {
  return {
    filter(value) {
      const words = value.toLocaleLowerCase().split(/\s+/).filter(Boolean);
      let shown = 0;
      this.$root.querySelectorAll("[data-settings-section]").forEach((section) => {
        let left = 0;
        section.querySelectorAll("[data-search]").forEach((card) => {
          const match = words.every((word) => card.dataset.search.includes(word));
          card.hidden = !match;
          if (match) left += 1;
        });
        section.hidden = left === 0;
        shown += left;
      });
      const none = this.$root.querySelector("[data-settings-none]");
      if (none) none.hidden = shown > 0;
    },
  };
}

export function settingsForm() {
  return {
    dirty: false,
    changed() {
      this.dirty = true;
    },
  };
}
