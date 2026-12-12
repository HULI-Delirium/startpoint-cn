#!/usr/bin/env node
/*
 * StarPoint CN - read-only player diagnostics.
 *
 * Usage (run inside the server directory, the one that holds .database\):
 *   node scripts\diagnose-player.cjs 642286638 642488416
 *
 * It opens .database\wdfp_data.db read-only, prints the rows that matter for
 * "stuck in a battle / cannot log in" reports, and writes nothing at all.
 * Works with the built-in node:sqlite (Node 22+) and falls back to
 * better-sqlite3 if the built-in module is unavailable.
 */
const fs = require("fs")
const path = require("path")

const root = path.resolve(__dirname, "..")
const dbPath = path.join(root, ".database", "wdfp_data.db")

if (!fs.existsSync(dbPath)) {
    console.error("database not found: " + dbPath)
    process.exit(2)
}

function open() {
    try {
        const { DatabaseSync } = require("node:sqlite")
        return new DatabaseSync(dbPath, { readOnly: true })
    } catch (e) {
        const Database = require("better-sqlite3")
        return new Database(dbPath, { readonly: true })
    }
}

const db = open()
function q(sql, ...args) {
    try {
        return db.prepare(sql).all(...args)
    } catch (e) {
        return [{ query_error: String(e && e.message) }]
    }
}


// .database\active_account.json decides which player an account logs into when
// an account owns more than one player row. Worth printing when a player says
// "it logs me into the wrong character".
function readActiveAccount(accountIds) {
    const file = path.join(root, ".database", "active_account.json")
    if (!fs.existsSync(file)) return { file, missing: true }
    try {
        const state = JSON.parse(fs.readFileSync(file, "utf8"))
        const defaults = state.defaultPlayers || {}
        const picked = {}
        for (const id of accountIds) if (id) picked[id] = defaults[id] ?? null
        return { file, mtime: fs.statSync(file).mtime.toISOString(), defaultPlayers: picked, selectedAccountId: state.selectedAccountId ?? null }
    } catch (e) {
        return { file, error: String(e && e.message) }
    }
}

const MODE15_MULTI_EVENT = 300098
const MODE15_LEGACY_HARD_MULTI_EVENT = 100098
const MODE15_RUSH_EVENT = 700098

const rawArgs = process.argv.slice(2)
const outArgIndex = rawArgs.indexOf("--out")
const outPath = outArgIndex >= 0 ? rawArgs[outArgIndex + 1] : null
const uids = rawArgs
    .filter((v) => /^\d+$/.test(v))
    .map((v) => Number(v))
    .filter((v) => Number.isFinite(v) && v > 0)

if (uids.length === 0) {
    console.error("usage: node scripts\\diagnose-player.cjs <uid> [uid...] [--out file]")
    process.exit(2)
}

const report = []
for (const uid of uids) {
    const out = { uid }

    out.login_sessions = q(
        `SELECT account_id, viewer_id, udid, expires_at
           FROM player_login_sessions WHERE viewer_id = ? LIMIT 5`, uid)

    // There are three keys on this server: viewer id (what the client knows),
    // account id (players.account_id) and player id (players.id). Resolve them
    // in that order and run every row query on the player ids.
    const sessionAccounts = out.login_sessions
        .map((s) => Number(s.account_id))
        .filter((v) => Number.isFinite(v) && v > 0)
    const accountIds = [...new Set([uid, ...sessionAccounts])]
    const aph = accountIds.map(() => "?").join(",")

    out.player = q(
        `SELECT id, name, account_id, leader_character_id, party_slot,
                transition_state, tutorial_step, last_login_time, stamina, boost_point
           FROM players WHERE id IN (${aph}) OR account_id IN (${aph})`,
        ...accountIds, ...accountIds)

    const playerIds = [...new Set(out.player
        .map((r) => Number(r.id))
        .filter((v) => Number.isFinite(v) && v > 0))]
    const ids = playerIds.length > 0 ? playerIds : accountIds
    out.ids_checked = { viewer: uid, accounts: accountIds, players: ids }
    const ph = ids.map(() => "?").join(",")

    out.active_quest = q(`SELECT * FROM players_active_quests WHERE player_id IN (${ph})`, ...ids)
    out.mode15_multi_progress = q(
        `SELECT player_id, section, quest_id, host_finished
           FROM players_quest_progress
          WHERE player_id IN (${ph}) AND quest_id BETWEEN ? AND ?`,
        ...ids, MODE15_MULTI_EVENT * 1000 + 1, MODE15_MULTI_EVENT * 1000 + 15)

    out.mode15_legacy_progress = q(
        `SELECT player_id, section, quest_id, host_finished
           FROM players_quest_progress
          WHERE player_id IN (${ph}) AND quest_id BETWEEN ? AND ?`,
        ...ids, MODE15_LEGACY_HARD_MULTI_EVENT * 1000 + 1, MODE15_LEGACY_HARD_MULTI_EVENT * 1000 + 15)

    out.rush_events = q(
        `SELECT * FROM players_rush_events WHERE player_id IN (${ph}) AND event_id IN (?, ?, ?)`,
        ...ids, MODE15_RUSH_EVENT, MODE15_MULTI_EVENT, MODE15_LEGACY_HARD_MULTI_EVENT)

    out.rush_played_parties = q(
        `SELECT * FROM players_rush_events_played_parties WHERE player_id IN (${ph}) AND event_id = ?`,
        ...ids, MODE15_RUSH_EVENT)

    out.parties = q(
        `SELECT player_id, slot, category, group_id,
                character_id_1, character_id_2, character_id_3,
                unison_character_1, unison_character_2, unison_character_3
           FROM players_parties WHERE player_id IN (${ph})`, ...ids)

    // Anything in the profile that cannot round-trip as a 16-bit id is worth
    // naming explicitly, because the client's strict check rejects it.
    const suspects = []
    const scan = (row, label) => {
        for (const [k, v] of Object.entries(row || {})) {
            if (typeof v === "number" && /character|leader|quest|play_id/.test(k) && v > 65535) {
                suspects.push(`${label}.${k}=${v}`)
            }
        }
    }
    ;(Array.isArray(out.player) ? out.player : []).forEach((r) => scan(r, "player"))
    ;(Array.isArray(out.parties) ? out.parties : []).forEach((r, i) => scan(r, `party[${i}]`))
    ;(Array.isArray(out.active_quest) ? out.active_quest : []).forEach((r, i) => scan(r, `active_quest[${i}]`))
    out.values_above_65535 = suspects

    out.active_account = readActiveAccount(out.login_sessions.map((s) => Number(s.account_id)))

    report.push(out)
}

const text = JSON.stringify(report, null, 2)

if (outPath) {
    fs.writeFileSync(outPath, text, "utf8")
    console.log("written: " + outPath + " (" + Buffer.byteLength(text, "utf8") + " bytes)")
}

// Console output is escaped to pure ASCII on purpose: a non-ASCII name piped
// through PowerShell gets transcoded and breaks the JSON.
const ascii = text.replace(/[^\x00-\x7F]/g, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"))
console.log("== StarPoint CN player diagnostics ==")
console.log("db: " + dbPath)
console.log(ascii)
