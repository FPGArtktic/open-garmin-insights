/**
 * The conversation on the Assistant screen, kept while the person moves between screens.
 *
 * The server holds the conversation itself, in memory, for as long as the application runs. This
 * holds what the screen shows of it, so that looking something up on the Activities screen and
 * coming back does not empty the page while the server still remembers every word. A reload of
 * the page, or a restart of the application, starts over; the screen says so.
 */
import type { AssistantAnswer } from './api'

export interface Exchange {
  /** Increasing, for keyed lists. */
  id: number
  question: string
  answer: AssistantAnswer | null
  /** An error code when the question could not be answered, else empty. */
  error: string
}

export const session = $state({
  conversationId: '',
  exchanges: [] as Exchange[],
  /** The model the conversation was started with, so a change in Settings ends it here too. */
  model: '',
})

let next = 1

export function newExchange(question: string): Exchange {
  return { id: next++, question, answer: null, error: '' }
}

/** Forget the conversation on this side; the next question starts a new one on the server. */
export function startOver() {
  session.conversationId = ''
  session.exchanges = []
  session.model = ''
}
