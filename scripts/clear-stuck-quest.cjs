#!/usr/bin/env node
/*
 * StarPoint CN - clear a stuck solo active quest (login loop after a
 * "cannot resume" battle). Read the companion script diagnose-player.cjs
 * first; this one writes to the database.
 *
 *   node scripts\clear-stuck-quest.cjs 9856 2066            # dry run, prints only
 *   node scripts\clear-stuck-quest.cjs 9856 2066 --apply     # backup + delete
 *
 * Behaviour:
 *   - finds every players_active_quests row of the given player ids
 *   - dry run prints them and exits (no writes at all)
 *   - --apply first writes a consistent backup (VACUUM INTO) next to the db,
 *     then deletes exactly those rows inside one transaction
 *   - never touches players_quest_progress, parties, items or coins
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

const args = process.argv.slice(2)
const apply = args.includes("--apply")
const playerIds = args.filter((a) => /^\d+$/.test(a)).map(Number)

if (playerIds.length === 0) {
    console.error("usage: node scripts\\clear-stuck-quest.cjs <playerId> [playerId...] [--apply]")
    process.exit(2)
}

const db = open(!apply)
db.exec("PRAGMA busy_timeout = 8000")

// Accept any of the three ids an operator may have at hand: player id,
// account id or viewer id. Resolve them all to players.id before touching
// anything, so a mistyped kind of id deletes nothing instead of the wrong row.
function resolvePlayerIds(values) {
    const out = new Set()
    const byId = db.prepare("SELECT id FROM players WHERE id = ? OR account_id = ?")
    const byViewer = db.prepare(`SELECT p.id AS id FROM players p
        JOIN player_login_sessions s ON s.account_id = p.account_id
        WHERE s.viewer_id = ?`)
    for (const v of values) {
        for (const r of byId.all(v, v)) out.add(Number(r.id))
        for (const r of byViewer.all(v)) out.add(Number(r.id))
    }
    return out.size > 0 ? [...out] : values
}

const targets = resolvePlayerIds(playerIds)
if (targets.join(",") !== playerIds.join(",")) {
    console.log("resolved to player ids: " + targets.join(", "))
}
const ph = targets.map(() => "?").join(",")
const rows = db.prepare(
    `SELECT player_id, play_id, quest_id, category, is_multi, room_number, started_at_ms
       FROM players_active_quests WHERE player_id IN (${ph})`).all(...targets)

if (rows.length === 0) {
    console.log("no active quest rows for player ids: " + playerIds.join(", "))
    process.exit(0)
}

console.log("active quest rows found:")
for (const r of rows) console.log("  " + JSON.stringify(r))

if (!apply) {
    console.log("")
    console.log("dry run only. re-run with --apply to back up and delete these rows.")
    process.exit(0)
}

const stamp = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14)
const backupPath = path.join(root, ".database", `wdfp_data.backup-${stamp}.db`)
db.exec(`VACUUM INTO '${backupPath.replace(/'/g, "''")}'`)
console.log("backup written: " + backupPath)

db.exec("BEGIN IMMEDIATE")
try {
    const del = db.prepare("DELETE FROM players_active_quests WHERE player_id = ? AND play_id = ?")
    let deleted = 0
    for (const r of rows) deleted += Number(del.run(r.player_id, r.play_id).changes || 0)
    db.exec("COMMIT")
    console.log("deleted " + deleted + " row(s)")
} catch (e) {
    db.exec("ROLLBACK")
    console.error("failed, rolled back: " + (e && e.message))
    process.exit(1)
}
