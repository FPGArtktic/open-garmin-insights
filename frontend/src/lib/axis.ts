/**
 * How many decimals an axis label needs, taken from the distance between the ticks.
 *
 * uPlot chooses where the ticks go, from the data's own range; the chart chooses how a value
 * reads. When the two are decided separately they disagree, and the disagreement is not
 * cosmetic. A format that rounds to whole numbers, on a chart whose ticks are 0.5 apart, prints
 * the tick at 115.5 as "116" -- half a unit from the value it names -- and the tick at 116 as
 * "116" as well, with nothing to tell a reader which is the honest one. Measured on the author's
 * own files: of 67 activities carrying altitude, six span less than 7 m and the flattest spans
 * 1.4 m, so the altitude chart had no whole-metre ticks to label.
 *
 * **Judging the labels afterwards does not work, and was tried.** A rule that dropped any label
 * reading back as a number more than half a step from its tick looked right and was unsound: a
 * format is free to change the scale, and `Recovery.svelte` has one that does, rendering seconds
 * as hours. "7.5" against a tick at 27000 is then nowhere near it, so every label on the sleep
 * chart was dropped -- in English only, because a Polish "7,5" is not a number to `Number()` and
 * escaped the judgement. The axis was blank in one language and right in the other.
 *
 * So the precision follows the step instead. There is nothing left to judge: a label rendered to
 * the step's own precision always names its tick exactly, whatever the format does elsewhere.
 */

/** The most decimals this will ask for. Beyond it an axis label is noise, not precision. */
const MOST_DECIMALS = 6

/**
 * The decimals needed to write *step* exactly, and so to write every tick exactly.
 *
 * uPlot's increments are 1, 2 or 5 times a power of ten, so this terminates quickly and lands on
 * the obvious answer: 1 needs none, 0.5 and 0.2 need one, 0.25 needs two.
 *
 * A step that is missing, zero or negative means uPlot did not say. Whole numbers are the answer
 * then, because that is what the charts here showed before any of this and a guess at more
 * precision would be invented, not measured.
 */
export function decimalsForStep(step: number): number {
  if (!Number.isFinite(step) || step <= 0) return 0
  for (let decimals = 0; decimals < MOST_DECIMALS; decimals += 1) {
    const scaled = step * 10 ** decimals
    // Not `Number.isInteger`: 0.1 * 10 is 1.0000000000000002 in binary floating point, and the
    // exact test would then ask for a decimal that is an artefact of the arithmetic.
    if (Math.abs(scaled - Math.round(scaled)) < 1e-9) return decimals
  }
  return MOST_DECIMALS
}

/**
 * The decimals a chart's own values want, for the figure shown beside the cursor.
 *
 * The cursor has no step to go by -- it names one measured value, not a tick -- so the span is
 * divided by the number of ticks an axis of this height draws, about four, to get the step the
 * axis would have had. A flat series has no span and reads as whole numbers.
 */
export function decimalsForSpan(values: readonly (number | null | undefined)[]): number {
  // A gap in a series is a real value in the array: `null` is how uPlot is told to break the
  // line. `Number.isFinite` rejects it along with `NaN`, so one filter covers both.
  const real = values.filter((value): value is number => Number.isFinite(value))
  if (real.length === 0) return 0
  const span = Math.max(...real) - Math.min(...real)
  if (span <= 0) return 0
  // By magnitude, not by exactness. `decimalsForStep` asks what it takes to write a number
  // exactly, which is the right question for uPlot's tidy 1-2-5 increments and the wrong one
  // for an arbitrary span: a pulse spanning 137 bpm divides into 34.25, which is exact only at
  // two decimals, and "145.00 bpm" beside the cursor would be worse than what it replaced.
  const step = span / 4
  return Math.max(0, Math.min(MOST_DECIMALS, Math.ceil(-Math.log10(step))))
}
