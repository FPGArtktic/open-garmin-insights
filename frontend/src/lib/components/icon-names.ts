/** The icon set's names, in their own module so components can import the type. */
export const ICON_NAMES = [
  'overview', 'activities', 'recovery', 'nutrition', 'fasting', 'weight', 'charts',
  'assistant', 'data', 'settings', 'components',
  'sun', 'moon', 'check', 'close', 'alert', 'info',
  'chevron-left', 'chevron-right', 'chevron-up', 'chevron-down', 'plus', 'minus', 'trash', 'search',
  'upload', 'refresh', 'external', 'power', 'help',
] as const

export type IconName = (typeof ICON_NAMES)[number]
