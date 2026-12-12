#!/usr/bin/env node
/*
 * StarPoint CN - read-only per-player column profile.
 *
 * Usage (inside the server directory, the one that holds .database\):
 *   node scripts\profile-player.cjs 642488416 642286638 --out profile.json
 *
 * For every table that carries a player_id, it prints a small profile for each
 * requested player instead of the rows themselves: row count, and per column
 * nulls / min / max / distinct (capped). Values outside signed 32-bit or
 * outside signed 16-bit are flagged, because those are the usual cause of a
 * client-side strict-check failure (C8700) on the load response.
 *
 * Read-only: opens with readOnly and never writes to the database.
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
        return []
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
    console.error("usage: node scripts\\profile-player.cjs <uid> [uid...] [--out file]")
    process.exit(2)
}

const SQLITE_INT_MAX = 2147483647
const SQLITE_INT_MIN = -2147483648

// Resolve viewer id -> account id -> player id, same three keys the server uses.
function resolvePlayerIds(uid) {
    const sessions = q(
        `SELECT account_id FROM player_login_sessions WHERE viewer_id = ? LIMIT 5`, uid)
    const accountIds = [...new Set([uid, ...sessions.map((s) => Number(s.account_id))])]
        .filter((v) => Number.isFinite(v) && v > 0)
    if (accountIds.length === 0) return { uid, accounts: [], players: [] }
    const aph = accountIds.map(() => "?").join(",")
    const rows = q(
        `SELECT id FROM players WHERE id IN (${aph}) OR account_id IN (${aph})`,
        ...accountIds, ...accountIds)
    return {
        uid,
        accounts: accountIds,
        players: [...new Set(rows.map((r) => Number(r.id)).filter((v) => Number.isFinite(v) && v > 0))],
    }
}

const tables = q(
    `SELECT name FROM sqlite_master
      WHERE type = 'table' AND sql LIKE '%player_id%' ORDER BY name`)
    .map((r) => r.name)

const report = []
const flagged = []

for (const uid of uids) {
    const ids = resolvePlayerIds(uid)
    const entry = { uid, ids_checked: ids, tables: {} }
    if (ids.players.length === 0) {
        report.push(entry)
        continue
    }
    const ph = ids.players.map(() => "?").join(",")

    for (const table of tables) {
        const columns = q(`PRAGMA table_info(${table})`).map((c) => c.name)
        const rows = q(`SELECT * FROM ${table} WHERE player_id IN (${ph})`, ...ids.players)
        const profile = { rows: rows.length, columns: {} }
        if (rows.length === 0) {
            entry.tables[table] = profile
            continue
        }
        for (const column of columns) {
            const values = rows.map((r) => r[column])
            const numbers = values.filter((v) => typeof v === "number" && Number.isFinite(v))
            const stat = {
                nulls: values.filter((v) => v === null || v === undefined).length,
                distinct: new Set(values.map((v) => (typeof v === "object" ? JSON.stringify(v) : String(v)))).size,
            }
            if (numbers.length > 0) {
                let min = numbers[0]
                let max = numbers[0]
                let nonInteger = 0
                for (const value of numbers) {
                    if (value < min) min = value
                    if (value > max) max = value
                    if (!Number.isInteger(value)) nonInteger++
                }
                stat.min = min
                stat.max = max
                if (nonInteger > 0) stat.nonInteger = nonInteger
                if (max > SQLITE_INT_MAX || min < SQLITE_INT_MIN) {
                    stat.overflow32 = true
                    flagged.push(`${uid}.${table}.${column} min=${min} max=${max}`)
                } else if (nonInteger > 0) {
                    flagged.push(`${uid}.${table}.${column} nonInteger=${nonInteger} (min=${min} max=${max})`)
                }
            }
            const strings = values.filter((v) => typeof v === "string")
            if (strings.length > 0) {
                stat.maxLength = Math.max(...strings.map((s) => s.length))
            }
            profile.columns[column] = stat
        }
        entry.tables[table] = profile
    }

    report.push(entry)
}

const text = JSON.stringify({ flagged, report }, null, 2)

if (outPath) {
    fs.writeFileSync(outPath, text, "utf8")
    console.log("written: " + outPath + " (" + Buffer.byteLength(text, "utf8") + " bytes)")
}

const ascii = text.replace(/[^\x00-\x7F]/g, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"))
console.log("== StarPoint CN column profile ==")
console.log("db: " + dbPath)
console.log("tables: " + tables.length)
console.log("flagged: " + flagged.length)
console.log(ascii.length > 20000 ? ascii.slice(0, 20000) + "... (truncated, use --out)" : ascii)
