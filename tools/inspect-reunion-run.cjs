#!/usr/bin/env node
'use strict'
// 测试服跑完重逢塔之后，用它回答 handoff §12.1 里服务端能回答的那几项：
//   3) 每层用的队伍是不是同一支（客户端有没有按 category 4 共用一支队）
//   4) 队伍落在哪个 category
//   以及每层的队长是否真的等于设计表（锁队长是否生效）。
//
//   node tools/inspect-reunion-run.cjs                       # 默认 .database/wdfp_data.db
//   node tools/inspect-reunion-run.cjs --db D:/startpoint-cn-test/.database/wdfp_data.db
//   node tools/inspect-reunion-run.cjs --player 21 --json
//
// 只读，不写库。库在服务器上跑着也能读（WAL 里未 checkpoint 的数据也能看到）。
const fs = require('node:fs')
const path = require('node:path')

const args = process.argv.slice(2)
const value = name => {
    const index = args.indexOf(name)
    return index >= 0 ? args[index + 1] : null
}
const has = name => args.includes(name)
const root = path.join(__dirname, '..')
const dbPath = path.resolve(value('--db') || path.join(root, '.database', 'wdfp_data.db'))
const onlyPlayer = value('--player') ? Number(value('--player')) : null
const EVENT = 700102

const leaders = require(path.join(root, 'assets', 'abyss-reunion', 'abyss_reunion_leaders.json'))
const expected = floor => leaders.leaders?.[String(floor)] || null

function main() {
    if (!fs.existsSync(dbPath)) {
        console.error(`[inspect] 找不到数据库：${dbPath}（--db 指定，或用 DATA_DIR 下的 .database/wdfp_data.db）`)
        process.exit(2)
    }
    const Database = require('better-sqlite3')
    const db = new Database(dbPath, { readonly: true, fileMustExist: true })
    try {
        const report = { db: dbPath, event: EVENT, players: [] }
        const playersQuery = onlyPlayer
            ? db.prepare(`SELECT DISTINCT player_id FROM players_rush_events_played_parties
                WHERE event_id = ? AND player_id = ?`).all(EVENT, onlyPlayer)
            : db.prepare(`SELECT DISTINCT player_id FROM players_rush_events_played_parties WHERE event_id = ?`).all(EVENT)

        for (const { player_id: playerId } of playersQuery) {
            const rounds = db.prepare(`SELECT round, character_id_1, character_id_2, character_id_3,
                    unison_character_id_1, unison_character_id_2, unison_character_id_3, battle_type
                FROM players_rush_events_played_parties
                WHERE player_id = ? AND event_id = ? ORDER BY round`).all(playerId, EVENT)
            const progress = safeAll(db, `SELECT event_id, folder_id FROM players_rush_events
                WHERE player_id = ? AND event_id = ?`, [playerId, EVENT])
            const parties = safeAll(db, `SELECT category, group_id, slot, character_id_1
                FROM players_parties WHERE player_id = ? ORDER BY category, group_id, slot`, [playerId])
            const categories = [...new Set(parties.map(row => row.category))].sort((a, b) => a - b)

            // 只看 2/3 号位与 unison：队长本来就逐层不同，混进签名会让"是否复用队伍"永远判定为新队伍。
            const tails = new Set(rounds.map(row =>
                [row.character_id_2, row.character_id_3,
                    row.unison_character_id_1, row.unison_character_id_2, row.unison_character_id_3].join('/')))
            const wrong = rounds.filter(row => {
                const want = expected(row.round)
                return want && row.character_id_1 !== want.character_id
            })

            const entry = {
                playerId,
                rounds: rounds.map(row => row.round),
                distinctTeammates: tails.size,
                partyCategories: categories,
                parties: parties.map(row => ({ category: row.category, group: row.group_id, slot: row.slot,
                    leader: row.character_id_1 })),
                leaders: rounds.map(row => ({ round: row.round, actual: row.character_id_1,
                    expected: expected(row.round)?.character_id ?? null })),
                wrongLeaders: wrong.map(row => row.round),
                progress,
            }
            report.players.push(entry)

            process.stdout.write(`\n[inspect] 玩家 ${playerId}\n`)
            process.stdout.write(`  已记录层：${entry.rounds.join(', ') || '（无）'}\n`)
            process.stdout.write(`  进度行：${progress.length ? JSON.stringify(progress) : '（无）'}\n`)
            process.stdout.write(`  队伍类别：${categories.length ? categories.join(', ') : '（无队伍）'}\n`)
            if (rounds.length > 1) {
                process.stdout.write(`  2/3 号位与 unison 的不同组合：${tails.size} 种`
                    + (tails.size === 1 ? ' ← 除队长外全程同一批人，可能就是同一支队伍逐层换队长\n' : '\n'))
            }
            if (wrong.length) {
                process.stdout.write(`  ⚠ 队长与设计表不符的层：${entry.wrongLeaders.join(', ')}（锁队长可能没生效）\n`)
            } else if (rounds.length) {
                process.stdout.write('  队长全部与设计表一致\n')
                if (rounds.length > 1) {
                    process.stdout.write('  → 逐层换队长可行：第 2 层起若复用上一层的队长，会被 4050 挡住、记录不下这行\n')
                }
            }
        }

        if (!report.players.length) {
            process.stdout.write(`[inspect] 库里没有 event ${EVENT} 的出战记录 —— 玩家还没打过，或者打的是别的赛事 id\n`)
        }
        if (has('--json')) process.stdout.write(`\n${JSON.stringify(report, null, 2)}\n`)
    } finally {
        db.close()
    }
}

function safeAll(db, sql, params) {
    try {
        return db.prepare(sql).all(...params)
    } catch {
        return []
    }
}

main()
