/**
 * Deep Abyss: Reunion (event 700102) floor rows.
 *
 * The reviewed content catalog pins both `assets/rush_event_quest.json` and the
 * loader hashes in `src/lib/assets.ts`, so the tower gets its own table and its
 * own resolver here.  Pushing the rows into the reviewed master (or editing
 * `assets.ts`) makes every existing Rush content definition mismatch and turns
 * content operations for 700099/700100 into 409s.
 *
 * `rushQuestSync` is the only resolver routes should use for Rush categories:
 * it answers Reunion floors from this table and delegates everything else.
 */
import reunionTable from "../../assets/abyss-reunion/abyss_reunion_quests.json"
import { getClearRewardSync, getQuestFromCategorySync } from "./assets"
import { BattleQuest, QuestCategory } from "./types/quest"
import { RushEventFolder } from "./types/rush"

interface ReunionQuestRow {
    name: string
    bRankTime: number
    aRankTime: number
    sRankTime: number
    sPlusRankTime: number
    rankPointReward: number
    characterExpReward: number
    manaReward: number
    poolExpReward: number
    rushEventId: number
    rushEventFolderId: number
    rushEventRound: number
    clearRewardId?: number
}

const table = reunionTable as unknown as { event_id: number; folder_id: number; rounds: number; quests: Record<string, ReunionQuestRow> }

export const ABYSS_REUNION_QUEST_ROWS: Readonly<Record<string, ReunionQuestRow>> = table.quests

/** Raw row for a Reunion floor, or undefined for every other quest. */
export function abyssReunionQuestRowSync(questId: number | string): ReunionQuestRow | undefined {
    return ABYSS_REUNION_QUEST_ROWS[String(questId)]
}

/** A Reunion floor as the Rush master would have described it, or null. */
export function abyssReunionQuestSync(questId: number | string): BattleQuest | null {
    const row = abyssReunionQuestRowSync(questId)
    if (row === undefined) return null
    return {
        name: row.name,
        bRankTime: row.bRankTime,
        aRankTime: row.aRankTime,
        sRankTime: row.sRankTime,
        sPlusRankTime: row.sPlusRankTime,
        rankPointReward: row.rankPointReward,
        characterExpReward: row.characterExpReward,
        manaReward: row.manaReward,
        poolExpReward: row.poolExpReward,
        rushEventId: row.rushEventId,
        rushEventFolderId: row.rushEventFolderId as RushEventFolder,
        rushEventRound: row.rushEventRound,
        clearReward: row.clearRewardId === undefined ? undefined : getClearRewardSync(row.clearRewardId) ?? undefined,
    } as BattleQuest
}

/** Rush quest resolver: Reunion floors come from the server-owned table. */
export function rushQuestSync(category: QuestCategory | number, questId: number | string): BattleQuest | null {
    return abyssReunionQuestSync(questId) ?? getQuestFromCategorySync(category as QuestCategory, questId)
}
