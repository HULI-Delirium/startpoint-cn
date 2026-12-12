import { QuestCategory } from "./types/quest"

export const ABYSS_NORMAL_EVENT_ID = 700099
export const ABYSS_EX_EVENT_ID = 700100
export const ABYSS_REUNION_EVENT_ID = 700102
export const ABYSS_EVENT_IDS = [
    ABYSS_NORMAL_EVENT_ID, ABYSS_EX_EVENT_ID, ABYSS_REUNION_EVENT_ID,
] as const
export const ABYSS_FINITE_FOLDER_ID = 1
export const ABYSS_ENDLESS_FOLDER_ID = 2
export const ABYSS_FINITE_ROUNDS = 30

export function isAbyssEvent(eventId: number): boolean {
    return ABYSS_EVENT_IDS.some(id => id === eventId)
}

/**
 * Published finite rounds per tower.  The 700099 normal tower keeps its legacy
 * 98-round window; the seasonal towers stop at the 30th floor.
 */
export function abyssFiniteRounds(eventId: number): number {
    return eventId === ABYSS_NORMAL_EVENT_ID ? 98 : ABYSS_FINITE_ROUNDS
}

/**
 * The reunion tower ships with the server's own asset tables: quest rows in
 * `assets/abyss-reunion/abyss_reunion_quests.json` (the reviewed master
 * `assets/rush_event_quest.json` is sha256-pinned by the content catalog and
 * must not gain rows), plus `assets/rush_event_quest_folder.json` and
 * `assets/rogue_event.json`.  The reviewed content catalog therefore has no
 * row for it, and every catalog lookup answers "unknown" - which the seasonal
 * defaults resolve to "closed".  Business gates must ask this predicate
 * instead of letting an absent catalog row shut a tower the server owns.
 */
export function isAbyssReunionEvent(eventId: number): boolean {
    return eventId === ABYSS_REUNION_EVENT_ID
}

export function isAbyssReunionQuest(category: number | string, questId: number | string): boolean {
    return abyssEventFromQuest(category, questId) === ABYSS_REUNION_EVENT_ID
}

export function abyssEventFromQuest(category: number | string, questId: number | string): number | null {
    const id = Number(questId)
    const eventId = Math.floor(id / 1000)
    return Number(category) === QuestCategory.RUSH_EVENT && Number.isSafeInteger(id)
        && isAbyssEvent(eventId) ? eventId : null
}

export function isAbyssExEndlessQuest(category: number | string, questId: number | string): boolean {
    return Number(category) === QuestCategory.RUSH_EVENT && Number(questId) === ABYSS_EX_EVENT_ID * 1000 + 99
}
