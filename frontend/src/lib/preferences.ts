/**
 * Choosing a language or a unit system, as opposed to merely holding one.
 *
 * The two stores behind these keep the choice in `localStorage` and nowhere else, which is what
 * makes the browser's own choice win over the backend's, as the design requires. But it also
 * meant that nothing a user did ever reached `settings.json`: the stored setting stayed at
 * whatever the first start detected, so a second browser, or the same one with its storage
 * cleared, went back to it. A screen offering to change the setting would have saved nothing and
 * looked like it had.
 *
 * So a *choice* goes to both: the store, which takes effect at once and wins, and the server,
 * which is the default every other browser starts from. The stores themselves stay out of it, on
 * purpose -- `App.svelte` calls them while taking the backend's own answer in, and the unit tests
 * call them with no server at all. A write path inside the store would send that answer straight
 * back where it came from, and would need a network in a test that has none.
 *
 * A failed save is not a failed choice. The interface is already in the new language; the
 * consequence is that the next browser starts in the old one, which is a smaller thing than
 * refusing to change the language of the one in front of the user.
 */
import { saveSettings } from './api'
import { setLanguage, type Language } from './i18n/index.svelte'
import { setUnits, type UnitSystem } from './units.svelte'

export function chooseLanguage(language: Language): void {
  setLanguage(language)
  void saveSettings({ language }).catch(() => undefined)
}

export function chooseUnits(units: UnitSystem): void {
  setUnits(units)
  void saveSettings({ units }).catch(() => undefined)
}
