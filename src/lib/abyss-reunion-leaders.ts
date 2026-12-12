import leaderData from "../../assets/abyss-reunion/abyss_reunion_leaders.json"
import { ABYSS_FINITE_ROUNDS, ABYSS_REUNION_EVENT_ID, abyssEventFromQuest } from "./abyss-modes"
import { QuestCategory } from "./types/quest"
import type { BattleRoster } from "./quest/battle-roster"

interface ReunionLeaderRow {
    quest_id: number
    character_id: number
    slot: number
}

/** The pinned leader always sits in the party's first main slot. */
export const ABYSS_REUNION_LEADER_SLOT = 0

const LEADERS: ReadonlyMap<number, number> = new Map(
    Object.values((leaderData as { leaders: Record<string, ReunionLeaderRow> }).leaders)
        .filter(row => Number.isSafeInteger(row.quest_id) && Number.isSafeInteger(row.character_id)
            && row.character_id > 0 && row.slot === ABYSS_REUNION_LEADER_SLOT)
        .map(row => [row.quest_id % 1000, row.character_id] as const),
)

if (LEADERS.size !== ABYSS_FINITE_ROUNDS) {
    throw new Error(
        `abyss_reunion_leaders.json must pin all ${ABYSS_FINITE_ROUNDS} reunion floors, got ${LEADERS.size}`,
    )
}

export class AbyssReunionLeaderError extends Error {
    readonly code = "ABYSS_LEADER_MISMATCH"
}

export function isAbyssReunionLeaderError(error: unknown): error is AbyssReunionLeaderError {
    return (error as { code?: string } | null)?.code === "ABYSS_LEADER_MISMATCH"
}

/** Round -> required main-slot leader character, or null when the floor does not pin one. */
export function abyssReunionLeaderForRound(round: number): number | null {
    return LEADERS.get(round) ?? null
}

export function abyssReunionLeaderForQuest(questId: number): number | null {
    return abyssEventFromQuest(QuestCategory.RUSH_EVENT, questId) === ABYSS_REUNION_EVENT_ID
        ? abyssReunionLeaderForRound(questId % 1000)
        : null
}

/**
 * Enforce the reunion leader lock inside the start transaction, on the roster
 * that was just captured.  A roster without a captured party (client-defined
 * recommended/fixed/history sources and fixed-party quests) cannot prove the
 * leader, so it fails closed instead of being treated as a pass.
 */
export function assertAbyssReunionLeader(questId: number, roster: BattleRoster): void {
    const expected = abyssReunionLeaderForQuest(questId)
    if (expected === null) return
    const actual = roster.party?.characters?.[ABYSS_REUNION_LEADER_SLOT]?.id ?? null
    if (actual !== expected) {
        throw new AbyssReunionLeaderError(
            `Reunion floor ${questId % 1000} requires leader ${expected} in main slot 1, `
            + `party ${actual === null ? "missing" : actual} was captured`,
        )
    }
}
