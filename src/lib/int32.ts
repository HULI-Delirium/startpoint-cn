/**
 * The client decodes every numeric field as a 32-bit integer; any value at or
 * above 2^31 shows up as null and the settlement screen dies with C8700
 * (`src/routes/web_api/validation.ts` uses the same bound for the same reason).
 *
 * Player counters such as `rank_point` accumulate across battles, so they must
 * be saturated here instead of wrapping past the client's limit.
 */
export const INT32_MAX = 2147483647

export function clampInt32(value: number): number {
    if (!Number.isFinite(value)) return INT32_MAX
    if (value > INT32_MAX) return INT32_MAX
    if (value < -2147483648) return -2147483648
    return value
}
