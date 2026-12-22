/**
 * Axis labels, and the one way an axis can lie.
 *
 * uPlot chooses where the ticks go and the chart chooses how a value reads. When the ticks come
 * closer together than the format can tell apart, the two disagree, and the disagreement is not
 * a cosmetic one. The default format rounds, so on a series spanning 0 to 3 uPlot picks a step
 * of 0.5 and the tick at **0.5** is labelled **"1"** -- `Math.round(0.5)` is 1. The label is then
 * drawn half a unit away from the value it names, and the next tick, the real 1, is labelled "1"
 * as well. A reader has no way to see which of the two is the honest one.
 *
 * Dropping the repeat is not the fix. Keeping the first of them keeps "1" at 0.5 and throws away
 * the tick that was right; there is no rule about repeats alone that puts the label back where it
 * belongs, because by then the information that it moved is gone.
 *
 * So the rule here is about placement, not repetition: **a label that reads back as a number has
 * to sit on that number.** One that does not is left out, the tick stays, and nothing is drawn
 * where it would be wrong. A label that does not read back as a number at all -- a pace of
 * `4:05`, a date -- is left alone, because nothing here can judge where it belongs.
 */

/**
 * The labels for one axis, with any that would sit away from the value it names left out.
 *
 * `null` means "no label at this tick": uPlot skips it and still draws the tick, which is what
 * makes this safe to apply to every axis rather than only the ones known to round.
 *
 * @param splits The tick values uPlot settled on, in order.
 * @param step The distance between them, as uPlot reports it. A step that is missing or not
 *   positive means uPlot did not say, so nothing is judged and every label is kept.
 * @param format How this chart renders a value.
 */
export function faithfulLabels(
  splits: number[],
  step: number,
  format: (value: number) => string,
): (string | null)[] {
  const judge = Number.isFinite(step) && step > 0
  return splits.map((split) => {
    const text = format(split)
    if (!judge) return text
    const reads = Number(text)
    // Not a number to begin with: a duration, a date, a locale's decimal comma. Where such a
    // label belongs is the chart's business, and it is left where the chart put it.
    if (!Number.isFinite(reads) || text.trim() === '') return text
    // Half a step is the whole tolerance there can be: beyond it the label is nearer to the
    // neighbouring tick than to this one, which is exactly the "1" drawn at 0.5.
    return Math.abs(reads - split) > step / 2 ? null : text
  })
}
