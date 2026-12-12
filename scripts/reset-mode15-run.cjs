#!/usr/bin/env node
/*
 * StarPoint CN - restore a player whose 幻想连战 (Fantasy / mode15) run is stuck.
 *
 * Mirrors resetMode15RunSync() in src/lib/mode15.ts: it drops the *current run*
 * progress rows and the rush folder markers, then re-selects the first folder.
 * Rush clear history rows (solo) are kept; only the run-scoped rows go away.
 *
 * Usage, inside the server directory (the one holding .database\):
 *   node scripts\reset-mode15-run.cjs 642488416            (dry run, prints only)
 *   node scripts\reset-mode15-run.cjs 642488416 --apply    (writes, with backup)
 *
 * --apply first writes a consistent copy of the database next to it
 * (.database\wdfp_data.backup-<UTC>.db), then changes rows in one transaction.
 */
const fs = require("fs")
const path = require("path")

const root = path.resolve(__dirname, "..")
const dbPath = path.join(root, ".database", "wdfp_data.db")
if (!fs.existsSync(dbPath)) {
    console.error("database not found: " + dbPath)
    process.exit(2)
}

function open(readOnly) {
    try {
        const { DatabaseSync } = require("node:sqlite")
        return new DatabaseSync(dbPath, { readOnly })
    } catch (e) {
        const Database = require("better-sqlite3")
        return new Database(dbPath, { readonly: readOnly })
    }
}

// mode15 constants (src/lib/mode15.ts)
const RUSH_EVENT_ID = 700098
const MULTI_EVENT_ID = 300098
const LEGACY_HARD_MULTI_EVENT_ID = 100098
const MULTI_STAGE_NUMBERS = [5, 10, 15]
// QuestCategory ordinals (src/lib/types/quest.ts)
const ADVENT_EVENT_SINGLE = 7
const ADVENT_EVENT_MULTI = 8
const HARD_MULTI_EVENT = 26

const rawArgs = process.argv.slice(2)
const apply = rawArgs.includes("--apply")
const uids = rawArgs.filter((v) => /^\d+$/.test(v)).map(Number)

if (uids.length === 0) {
    console.error("usage: node scripts\\reset-mode15-run.cjs <uid> [uid...] [--apply]")
    process.exit(2)
}

function resolvePlayerIds(read, uid) {
    const sessions = read.prepare(`SELECT account_id FROM player_login_sessions WHERE viewer_id = ? LIMIT 5`).all(uid)
    const accounts = [...new Set([uid, ...sessions.map((s) => Number(s.account_id))])]
        .filter((v) => Number.isFinite(v) && v > 0)
    if (accounts.length === 0) return []
    const ph = accounts.map(() => "?").join(",")
    const rows = read.prepare(`SELECT id FROM players WHERE id IN (${ph}) OR account_id IN (${ph})`).all(...accounts, ...accounts)
    return [...new Set(rows.map((r) => Number(r.id)).filter((v) => Number.isFinite(v) && v > 0))]
}

const read = open(true)
const plan = []

for (const uid of uids) {
    for (const playerId of resolvePlayerIds(read, uid)) {
        const progress = read.prepare(`
            SELECT section, quest_id, finished, host_finished
            FROM players_quest_progress
            WHERE player_id = ?
              AND (
                    (section IN (?, ?) AND quest_id BETWEEN ? AND ?)
                 OR (section = ? AND quest_id BETWEEN ? AND ?)
              )
            ORDER BY quest_id`).all(
            playerId,
            ADVENT_EVENT_SINGLE, ADVENT_EVENT_MULTI,
            MULTI_EVENT_ID * 1000 + 1, MULTI_EVENT_ID * 1000 + MULTI_STAGE_NUMBERS.length,
            HARD_MULTI_EVENT,
            LEGACY_HARD_MULTI_EVENT_ID * 1000 + 1, LEGACY_HARD_MULTI_EVENT_ID * 1000 + MULTI_STAGE_NUMBERS.length,
        )
        const played = read.prepare(`
            SELECT COUNT(*) AS n FROM players_rush_events_played_parties
            WHERE player_id = ? AND event_id = ?`).get(playerId, RUSH_EVENT_ID).n
        const cleared = read.prepare(`
            SELECT COUNT(*) AS n FROM players_rush_events_cleared_folders
            WHERE player_id = ? AND event_id = ?`).get(playerId, RUSH_EVENT_ID).n
        const rushEvent = read.prepare(`
            SELECT active_rush_battle_folder_id AS folder, endless_battle_max_round AS maxRound
            FROM players_rush_events WHERE player_id = ? AND event_id = ?`).get(playerId, RUSH_EVENT_ID)
        plan.push({ uid, playerId, progress, played, cleared, rushEvent })
    }
}

read.close()

console.log("== reset mode15 run ==")
console.log("database : " + dbPath)
console.log("mode     : " + (apply ? "APPLY (will write)" : "dry run (no writes)"))
for (const item of plan) {
    console.log(`\nplayer ${item.playerId} (uid ${item.uid})`)
    console.log(`  rush_events            : folder=${item.rushEvent ? item.rushEvent.folder : "no row"} maxRound=${item.rushEvent ? item.rushEvent.maxRound : "-"}`)
    console.log(`  run progress rows      : ${item.progress.length}`)
    for (const row of item.progress) {
        console.log(`    section=${row.section} quest=${row.quest_id} finished=${row.finished} host_finished=${row.host_finished}`)
    }
    console.log(`  played-party markers   : ${item.played}`)
    console.log(`  cleared-folder markers : ${item.cleared}`)
}

if (!apply) {
    console.log("\nnothing written. re-run with --apply to reset the run.")
    process.exit(0)
}

const totalRows = plan.reduce((sum, p) => sum + p.progress.length + p.played + p.cleared, 0)
if (totalRows === 0) {
    console.log("\nnothing to reset for these players.")
    process.exit(0)
}

const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\..*$/, "Z")
const backupPath = path.join(root, ".database", `wdfp_data.backup-${stamp}.db`)

const db = open(false)
db.exec("PRAGMA busy_timeout = 8000")
db.prepare("VACUUM INTO ?").run(backupPath)
console.log("\nbackup   : " + backupPath)

let changed = 0
db.exec("BEGIN IMMEDIATE")
try {
    for (const item of plan) {
        changed += db.prepare(`
            DELETE FROM players_quest_progress
            WHERE player_id = ?
              AND (
                    (section IN (?, ?) AND quest_id BETWEEN ? AND ?)
                 OR (section = ? AND quest_id BETWEEN ? AND ?)
              )`).run(
            item.playerId,
            ADVENT_EVENT_SINGLE, ADVENT_EVENT_MULTI,
            MULTI_EVENT_ID * 1000 + 1, MULTI_EVENT_ID * 1000 + MULTI_STAGE_NUMBERS.length,
            HARD_MULTI_EVENT,
            LEGACY_HARD_MULTI_EVENT_ID * 1000 + 1, LEGACY_HARD_MULTI_EVENT_ID * 1000 + MULTI_STAGE_NUMBERS.length,
        ).changes
        changed += db.prepare(`DELETE FROM players_rush_events_played_parties WHERE player_id = ? AND event_id = ?`)
            .run(item.playerId, RUSH_EVENT_ID).changes
        changed += db.prepare(`DELETE FROM players_rush_events_cleared_folders WHERE player_id = ? AND event_id = ?`)
            .run(item.playerId, RUSH_EVENT_ID).changes
        db.prepare(`
            INSERT INTO players_rush_events (
                player_id, event_id, active_rush_battle_folder_id,
                endless_battle_max_round, endless_battle_max_round_time,
                endless_battle_max_round_character_id_1,
                endless_battle_max_round_character_id_2,
                endless_battle_max_round_character_id_3,
                endless_battle_max_round_character_evolution_img_lvl_1,
                endless_battle_max_round_character_evolution_img_lvl_2,
                endless_battle_max_round_character_evolution_img_lvl_3
            ) VALUES (?, ?, 1, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL)
            ON CONFLICT(player_id, event_id) DO UPDATE SET
                active_rush_battle_folder_id = 1,
                endless_battle_max_round = NULL,
                endless_battle_max_round_time = NULL,
                endless_battle_max_round_character_id_1 = NULL,
                endless_battle_max_round_character_id_2 = NULL,
                endless_battle_max_round_character_id_3 = NULL,
                endless_battle_max_round_character_evolution_img_lvl_1 = NULL,
                endless_battle_max_round_character_evolution_img_lvl_2 = NULL,
                endless_battle_max_round_character_evolution_img_lvl_3 = NULL`).run(item.playerId, RUSH_EVENT_ID)
    }
    db.exec("COMMIT")
} catch (error) {
    db.exec("ROLLBACK")
    console.error("failed, rolled back: " + (error instanceof Error ? error.message : String(error)))
    process.exitCode = 1
} finally {
    db.close()
}

console.log("rows changed: " + changed)
console.log("done. the player can log in again without a server restart.")
