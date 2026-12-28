export const SPEEDS = [1, 0.75, 0.5] as const

export type Speed = (typeof SPEEDS)[number]
