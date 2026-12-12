'use strict'
// tools/inspect-reunion-run.cjs 的判读逻辑：造一个临时库，喂进"队长对/队长错/同一支队伍"三种情况，
// 确认它能把 §12.1 那几项读出来——这脚本是部署方跑完测试后唯一的证据来源，不能被静默改坏。
const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { spawnSync } = require('node:child_process')
const Database = require('better-sqlite3')

const root = path.resolve(__dirname, '..')
const leaders = require('../assets/abyss-reunion/abyss_reunion_leaders.json').leaders

function fixture(rounds) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'reunion-inspect-'))
    const file = path.join(dir, 'wdfp_data.db')
    const db = new Database(file)
    db.exec(`CREATE TABLE players_rush_events (player_id INTEGER, event_id INTEGER, folder_id INTEGER,
            PRIMARY KEY(player_id,event_id,folder_id));
        CREATE TABLE players_parties (slot INTEGER, player_id INTEGER, group_id INTEGER, category INTEGER,
            character_id_1 INTEGER);
        CREATE TABLE players_rush_events_played_parties (character_id_1 INTEGER, character_id_2 INTEGER,
            character_id_3 INTEGER, unison_character_id_1 INTEGER, unison_character_id_2 INTEGER,
            unison_character_id_3 INTEGER, player_id INTEGER, event_id INTEGER, round INTEGER,
            battle_type INTEGER);`)
    db.prepare('INSERT INTO players_rush_events VALUES (?,?,?)').run(7, 700102, 1)
    db.prepare('INSERT INTO players_parties VALUES (1,7,1,4,?)').run(leaders['1'].character_id)
    for (const { round, leader } of rounds) {
        db.prepare(`INSERT INTO players_rush_events_played_parties
            (character_id_1, character_id_2, character_id_3, unison_character_id_1, unison_character_id_2,
             unison_character_id_3, player_id, event_id, round, battle_type)
            VALUES (?,?,?,?,?,?,?,?,?,?)`).run(leader, 300, 301, 400, 0, 0, 7, 700102, round, 0)
    }
    db.close()
    return { dir, file }
}

function inspect(file) {
    const run = spawnSync(process.execPath, [path.join(root, 'tools', 'inspect-reunion-run.cjs'), '--db', file],
        { cwd: root, encoding: 'utf8' })
    return { status: run.status, out: `${run.stdout}${run.stderr}` }
}

test('a healthy run reports every floor with the pinned leader', () => {
    const rounds = [1, 2, 3].map(round => ({ round, leader: leaders[String(round)].character_id }))
    const { dir, file } = fixture(rounds)
    try {
        const { status, out } = inspect(file)
        assert.equal(status, 0, out)
        assert.match(out, /已记录层：1, 2, 3/)
        assert.match(out, /队伍类别：4/)
        assert.match(out, /队长全部与设计表一致/)
        assert.match(out, /逐层换队长可行/)
        assert.match(out, /不同组合：1 种/)
    } finally {
        fs.rmSync(dir, { recursive: true, force: true })
    }
})

test('a floor cleared with the wrong leader is called out', () => {
    const rounds = [{ round: 1, leader: leaders['1'].character_id }, { round: 2, leader: 42 }]
    const { dir, file } = fixture(rounds)
    try {
        const { status, out } = inspect(file)
        assert.equal(status, 0, out)
        assert.match(out, /队长与设计表不符的层：2/)
    } finally {
        fs.rmSync(dir, { recursive: true, force: true })
    }
})

test('an untouched database says so instead of printing nothing', () => {
    const { dir, file } = fixture([])
    try {
        const { status, out } = inspect(file)
        assert.equal(status, 0, out)
        assert.match(out, /没有 event 700102 的出战记录/)
    } finally {
        fs.rmSync(dir, { recursive: true, force: true })
    }
})
