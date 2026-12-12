#!/usr/bin/env node
/*
 * StarPoint CN - read-only party / character diagnostics.
 *
 * Usage (run inside the server directory, the one that holds .database\):
 *   node scripts\diagnose-parties.cjs 642488416 642286638 --out parties.json
 *
 * Read-only. Prints small summaries, never the full 800-row party dump:
 *   - player row + which global party id party_slot points at
 *   - parties: totals, categories, groups
 *   - orphan parties: rows whose character ids the player does not own
 *
 * Works with the built-in node:sqlite (Node 22+) and falls back to better-sqlite3.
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

const rawArgs = process.argv.slice(2)
const outArgIndex = rawArgs.indexOf("--out")
const outPath = outArgIndex >= 0 ? rawArgs[outArgIndex + 1] : null
const uids = rawArgs
    .filter((v) => /^\d+$/.test(v))
    .map((v) => Number(v))
    .filter((v) => Number.isFinite(v) && v > 0)

if (uids.length === 0) {
    console.error("usage: node scripts\\diagnose-parties.cjs <uid> [uid...] [--out file]")
    process.exit(2)
}

const PARTY_CHAR_COLUMNS = [
    "character_id_1", "character_id_2", "character_id_3",
    "unison_character_1", "unison_character_2", "unison_character_3",
]

const report = []
for (const uid of uids) {
    const out = { uid }

    const sessions = q(
        `SELECT account_id, viewer_id, udid, expires_at
           FROM player_login_sessions WHERE viewer_id = ? LIMIT 5`, uid)
    out.login_sessions = sessions

    const sessionAccounts = sessions
        .map((s) => Number(s.account_id))
        .filter((v) => Number.isFinite(v) && v > 0)
    const accountIds = [...new Set([uid, ...sessionAccounts])]
    const aph = accountIds.map(() => "?").join(",")

    out.player = q(
        `SELECT id, account_id, party_slot, leader_character_id, tutorial_step
           FROM players WHERE id IN (${aph}) OR account_id IN (${aph})`,
        ...accountIds, ...accountIds)

    const playerIds = [...new Set(out.player
        .map((r) => Number(r.id))
        .filter((v) => Number.isFinite(v) && v > 0))]
    out.ids_checked = { viewer: uid, accounts: accountIds, players: playerIds }
    if (playerIds.length === 0) {
        report.push(out)
        continue
    }
    const ph = playerIds.map(() => "?").join(",")

    // party_slot is a *global* party id: group = (id-1)/10+1, slot = (id-1)%10+1
    out.party_slot_resolution = out.player.map((p) => {
        const g = Number(p.party_slot)
        return {
            player_id: p.id,
            party_slot: g,
            group_id: Number.isFinite(g) && g > 1 ? Math.floor((g - 1) / 10) + 1 : (g === 1 ? 1 : null),
            slot: Number.isFinite(g) && g >= 1 ? ((g - 1) % 10) + 1 : null,
        }
    })

    const ownedRows = q(
        `SELECT id FROM players_characters WHERE player_id IN (${ph})`, ...playerIds)
    const owned = new Set(ownedRows.map((r) => Number(r.id)).filter((v) => Number.isFinite(v)))
    out.characters_owned = owned.size

    const parties = q(
        `SELECT player_id, slot, category, group_id,
                character_id_1, character_id_2, character_id_3,
                unison_character_1, unison_character_2, unison_character_3
           FROM players_parties WHERE player_id IN (${ph})`, ...playerIds)

    const cats = {}
    const groups = {}
    const slots = {}
    for (const r of parties) {
        cats[r.category] = (cats[r.category] || 0) + 1
        groups[r.group_id] = (groups[r.group_id] || 0) + 1
        slots[r.slot] = (slots[r.slot] || 0) + 1
    }
    out.parties_summary = {
        rows: parties.length,
        categories: cats,
        groups,
        slots,
    }

    const groupRows = q(
        `SELECT id, color_id, category FROM players_party_groups WHERE player_id IN (${ph})`,
        ...playerIds)
    out.party_groups_rows = groupRows
    out.party_groups_missing = (() => {
        const have = new Set(groupRows.map((r) => Number(r.id)).filter((v) => Number.isFinite(v)))
        return [...new Set(parties.map((r) => Number(r.group_id)))]
            .filter((g) => !have.has(g))
    })()

    // Rows that point at a character the player does not own are the best
    // candidate for a client-side strict-check failure (C8700) on load.
    const orphans = []
    for (const r of parties) {
        const bad = PARTY_CHAR_COLUMNS
            .filter((c) => r[c] !== null && r[c] !== undefined && r[c] > 0 && !owned.has(Number(r[c])))
            .map((c) => state(c, r[c]))
        if (bad.length > 0) {
            orphans.push({
                player_id: r.player_id,
                slot: r.slot,
                category: r.category,
                group_id: r.group_id,
                unknown: bad,
            })
        }
    }
    out.party_orphans_count = orphans.length
    out.party_orphans = orphans.slice(0, 20)

    out.active_quest_count = (q(
        `SELECT player_id, play_id FROM players_active_quests WHERE player_id IN (${ph})`,
        ...playerIds) || []).length

    report.push(out)
}

function state(column, value) {
    return column + "=" + value
}

const text = JSON.stringify(report, null, 2)

if (outPath) {
    fs.writeFileSync(outPath, text, "utf8")
    console.log("written: " + outPath + " (" + Buffer.byteLength(text, "utf8") + " bytes)")
}

// Pure ASCII on purpose: non-ASCII piped through PowerShell gets transcoded.
const ascii = text.replace(/[^\x00-\x7F]/g, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"))
console.log("== StarPoint CN party diagnostics ==")
console.log("db: " + dbPath)
console.log(ascii)
