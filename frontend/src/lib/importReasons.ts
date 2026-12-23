import { t } from './i18n/index.svelte'

/**
 * The reasons this application decides for itself, and so can say in either language.
 *
 * Anything else in `detail` is the words of a library that failed, and is shown as it came:
 * a diagnostic is worth more intact and in English than paraphrased into a sentence nobody
 * wrote. `t()` returns the key itself when a translation is missing, so a code is checked
 * against this list rather than against what `t()` gives back.
 *
 * One list for every place an import is reported -- the upload, its history and the watch
 * folder -- so a code added for one of them cannot reach another in English. A test reads this
 * block from the source and compares it with the codes the importer writes.
 */
const REASONS = new Set([
  'not_a_fit_file',
  'not_an_activity_file',
  'no_start_time',
  'archive_unreadable',
  'archive_has_no_fit_file',
  'garmin_no_original_file',
  'sets_and_lengths_added',
])

/** The sentence for an import's `detail`, or the detail itself when it is a library's words. */
export function importReason(detail: string | null | undefined): string {
  if (!detail) return ''
  return REASONS.has(detail) ? t(`data.reason.${detail}`) : detail
}
