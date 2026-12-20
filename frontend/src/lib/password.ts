/**
 * The one rule for a backup password, shared by every screen that asks for one.
 *
 * Two places ask: writing a single backup by hand, and storing the password the schedule uses.
 * They are different actions with different consequences, but the password they take is the
 * same password, checked by the same `crypto.MIN_PASSWORD_LENGTH` on the way in. A second copy
 * of the number here would eventually disagree with the first, and the way it would show up is
 * a field that accepts a password the server then refuses.
 *
 * A *code* comes back, not a sentence: this module has no business knowing which language the
 * interface is in, and the sentences live in the i18n files like every other string.
 */

/**
 * Must match `crypto.MIN_PASSWORD_LENGTH`.
 *
 * Deliberately not fetched from the backend. It is a constant of the file format, not a setting,
 * and a round trip to learn it would make the field unable to say anything until it answered.
 * The parity test in the interface suite is what keeps the two honest.
 */
export const MIN_PASSWORD = 12

/** Why a pair of password fields is not yet usable, or `''` when it is. */
export type PasswordProblem = 'mismatch' | 'short' | ''

/**
 * Check a password typed twice.
 *
 * Both fields empty is **not** a problem: on the manual backup screen it means "write it
 * unencrypted", and a field that turns red before anything has been typed is noise. A caller
 * that requires a password asks for one separately -- emptiness is its business, not this
 * function's, because the two screens disagree about what empty means.
 *
 * Mismatch is reported before length. Someone who has mistyped one of the two needs to be told
 * that, not told that the shorter of their two attempts is too short.
 */
export function passwordProblem(password: string, again: string): PasswordProblem {
  if (!password && !again) return ''
  if (password !== again) return 'mismatch'
  if (password.length < MIN_PASSWORD) return 'short'
  return ''
}
