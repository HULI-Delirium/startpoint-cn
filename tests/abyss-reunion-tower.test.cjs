'use strict'
// Deep Abyss: Reunion (event 700102) is a server-declared tower: its floor rows
// live in assets/abyss-reunion/abyss_reunion_quests.json (NOT in the reviewed
// assets/rush_event_quest.json, which the content catalog sha256-pins) and its
// floor plan in assets/abyss-reunion/, so the reviewed content catalog has no
// row for the event either.  These cases pin the two
// things that must survive that: the tower still opens, and only the pinned
// leader can start a floor.
const test = require('node:test'), assert = require('node:assert/strict')
const fs = require('node:fs'), os = require('node:os'), path = require('node:path')
const Fastify = require('fastify')
const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'abyss-reunion-'))
Object.assign(process.env, { DATA_DIR: directory, GACHA_SEED_DIR: path.join(directory, 'seeds'),
    CN_WRITER_THREAD: '0', GAME_ROUTINE_LOGS: 'off', GAME_VERBOSE_LOGS: 'false' })
const load = name => require(path.join(__dirname, '..', 'out', name))
load('data').initializeDatabase()
const db = load('data/db').getDb(), players = load('data/domains/player'), rush = load('data/domains/rushEvent')
const parties = load('data/domains/party'), characters = load('data/domains/character')
const single = load('routes/api/singleBattleQuest'), writer = load('lib/persistence/writer-client')
const { QuestCategory } = load('lib/types'), CATEGORY = QuestCategory.RUSH_EVENT
const EVENT = 700102, ROUNDS = 30
const leaders = require('../assets/abyss-reunion/abyss_reunion_leaders.json')
const leaderOf = round => leaders.leaders[String(round)].character_id
const quest = round => EVENT * 1000 + round
const outsider = 243001
const partyCategory = load('lib/rush-party-categories').partyCategoryForRushEvent(EVENT)
let app, sequence = 0

async function makeApp() {
    const value = Fastify({ logger: false })
    value.addHook('onSend', (_request, reply, payload, done) => done(null,
        String(reply.getHeader('content-type')).startsWith('application/x-msgpack') && typeof payload === 'object'
            ? JSON.stringify(payload) : payload))
    await value.register(load('routes/api/rushEvent').default, { prefix: '/rush' })
    await value.register(single.default, { prefix: '/single' })
    await value.ready()
    return value
}
function saveParty(p, leader, category = partyCategory) {
    parties.updatePlayerPartySync(p.id, 1, { category, name: 'Reunion', characterIds: [leader, null, null],
        unisonCharacterIds: [null, null, null], equipmentIds: [300101, null, null],
        abilitySoulIds: [300101, null, null], edited: true, options: { allowOtherPlayersToHealMe: true } }, 1)
}
function fixture() {
    const account = load('data/domains/account').insertAccountSync({ appId: 'wf_cn', idpAlias: '', idpCode: 'reunion',
        idpId: `reunion-${++sequence}`, status: 'normal' })
    const p = { id: players.insertDefaultPlayerSync(account.id).id, viewer: 868000000 + sequence }
    load('data/activeAccount').saveAccountDefaultPlayer(account.id, p.id)
    load('data/domains/session').insertSessionWithTokenSync({ token: String(p.viewer), accountId: account.id,
        type: 2, expires: new Date('2099-01-01T00:00:00Z') })
    const roster = [leaderOf(1), leaderOf(2), leaderOf(3), outsider]
    for (const id of roster) {
        assert.ok(load('lib/character').givePlayerCharacterSync(p.id, id), `character ${id}`)
        characters.updatePlayerCharacterSync(p.id, id, { exp: 0 })
    }
    players.updatePlayerSync({ id: p.id, rankPoint: 1_000_000_000, partySlot: 1 })
    saveParty(p, outsider)
    return p
}
const posted = (url, payload) => app.inject({ method: 'POST', url, payload })
const code = result => {
    assert.equal(result.statusCode, 200, result.body)
    return result.json().data_headers.result_code
}
const start = (p, round, extra = {}) => posted('/rush/battle/start', {
    viewer_id: p.viewer, quest_id: quest(round), party_id: 1, play_id: `reunion-${p.id}-${round}-${sequence}`,
    is_auto_start_mode: false, ...extra })
const finish = (p, round, play, extra = {}) => posted('/single/finish', {
    viewer_id: p.viewer, quest_id: quest(round), category: CATEGORY, play_id: play, continue_count: 0,
    elapsed_time_ms: 1000, score: 100, add_mana: 0, is_accomplished: true, is_restored: false,
    statistics: { clear_phase: 1, party: { characters: [{ id: leaderOf(round) }, null, null],
        unison_characters: [null, null, null], equipments: [{ id: 300102 }, null, null],
        ability_soul_ids: [300102, null, null] } }, api_count: 2, ...extra })
const playedRounds = p => db.prepare(`SELECT round FROM players_rush_events_played_parties
    WHERE player_id=? AND event_id=? AND battle_type=0 ORDER BY round`).all(p.id, EVENT).map(row => row.round)
const activeQuest = p => db.prepare('SELECT quest_id FROM players_active_quests WHERE player_id=?').get(p.id)

if (false) test('placeholder')
test.before(async () => { app = await makeApp() })
test.after(async () => {
    try { await writer.stopSqliteWriter(); if (app) await app.close() }
    finally { try { await load('lib/seed-validator').default.close() } finally {
        if (db.open) db.close()
        assert.equal(path.dirname(fs.realpathSync(directory)), fs.realpathSync(os.tmpdir()))
        fs.rmSync(directory, { recursive: true })
    } }
})

test('the tower has one pinned leader per floor and every floor is registered', () => {
    assert.equal(leaders.event_id, EVENT)
    assert.equal(leaders.rounds, ROUNDS)
    assert.equal(new Set(Object.keys(leaders.leaders)).size, ROUNDS)
    const ids = new Set()
    for (let round = 1; round <= ROUNDS; round++) {
        const row = load('lib/abyss-reunion-quests').rushQuestSync(CATEGORY, quest(round))
        assert.ok(row, `quest ${quest(round)}`)
        assert.equal(row.rushEventId, EVENT)
        assert.equal(row.rushEventRound, round)
        ids.add(leaderOf(round))
    }
    assert.equal(ids.size, ROUNDS, 'leaders are unique across the tower')
    // The reviewed Rush master is sha256-pinned by the content catalog: a single
    // reunion row in it invalidates every existing Rush content definition.
    const reviewed = require('../assets/rush_event_quest.json')
    assert.equal(Object.keys(reviewed).filter(key => key.startsWith(String(EVENT))).length, 0,
        'reunion floors must not be written into assets/rush_event_quest.json')
})

test('a tower without a content-catalog row still opens and selects folder 1', async t => {
    const p = fixture()
    await t.test('summary creates the event row instead of treating the tower as closed content', async () => {
        const result = await posted('/rush/summary', { viewer_id: p.viewer, event_id: EVENT })
        assert.equal(result.statusCode, 200, result.body)
        assert.ok(rush.getPlayerRushEventSync(p.id, EVENT), 'summary persisted the tower state')
    })
    await t.test('select_folder accepts the finite folder', async () => {
        assert.equal(code(await posted('/rush/select_folder', { viewer_id: p.viewer, event_id: EVENT, folder_id: 1 })), 1)
        assert.equal(rush.getPlayerRushEventSync(p.id, EVENT).activeRushBattleFolderId, 1)
    })
})

test('only the pinned leader starts a floor', async t => {
    const p = fixture()
    await t.test('a wrong leader is rejected with 4050 and persists nothing', async () => {
        assert.equal(code(await start(p, 1)), 4050)
        assert.equal(activeQuest(p), undefined)
        assert.deepEqual(playedRounds(p), [])
    })
    await t.test('party_id sources that resolve to no roster fail closed', async () => {
        // captureBattleRosterSync answers {party:null} for these client-owned ids.
        assert.equal(code(await start(p, 1, { party_id: 1000 })), 4050)
        assert.equal(activeQuest(p), undefined)
    })
    await t.test('the pinned leader starts and settles floor 1', async () => {
        saveParty(p, leaderOf(1))
        const play = `reunion-pinned-${p.id}`
        assert.equal(code(await start(p, 1, { play_id: play })), 1)
        assert.equal(code(await finish(p, 1, play)), 1)
        assert.deepEqual(playedRounds(p), [quest(1)])
    })
    await t.test('a floor cannot be skipped before its predecessor settles', async () => {
        saveParty(p, leaderOf(3))
        assert.equal(code(await start(p, 3)), 4050)
        assert.deepEqual(playedRounds(p), [quest(1)])
    })
    await t.test('the next floor opens for its own pinned leader', async () => {
        saveParty(p, leaderOf(2))
        assert.equal(code(await start(p, 2)), 1)
    })
})

test('once the patch publishes the fingerprint, a stale client cannot start a floor', async () => {
    // §12 步 3 的行为：装了重置标记后 res_ver 必须是已含该补丁的版本，
    // 否则 isStaleAbyssClient 判 stale，battle/start 回 4050 + asset_update。
    const version = load('lib/version')
    const original = version.getPatchManifest
    const staged = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'assets', 'asset-patch', 'manifest.json'), 'utf8'))
    // 补丁重出后指纹会变：跑 tools/compute_reunion_revision.py 拿新值改这里
    // （部署时 tools/verify-reunion-deployment.cjs --runtime 会拿清单里的真值再校一遍）。
    const revision = '7376b388211bbc0d5ccd1a832864cd950210765e8018b6cfacd8ff357a72b1f8'
    staged.patches = (staged.patches || []).filter(item => !String(item.id || '').startsWith('abyss-reunion-tower'))
    staged.patches.push({ id: 'abyss-reunion-tower-1.4.358', type: 'patch', version: '1.4.358',
        depends_on: '1.4.356', enabled: true,
        rush_tower_resets: { 'rush:700102': revision },
        quest_time_revisions: { 'rush:700102': revision } })
    version.getPatchManifest = () => staged
    // headers 必须是 inject 的顶层选项，塞进 payload 里没意义。
    const startFrom = (p, resVer) => app.inject({
        method: 'POST', url: '/rush/battle/start',
        payload: { viewer_id: p.viewer, quest_id: quest(1), party_id: 1, play_id: `gate-${p.id}`,
            is_auto_start_mode: false },
        ...(resVer ? { headers: { res_ver: resVer } } : {}) })
    try {
        const stale = fixture()
        saveParty(stale, leaderOf(1))
        const refused = await startFrom(stale, '1.4.356')
        assert.equal(code(refused), 4050, 'the old resource version must be refused')
        assert.equal(refused.json().data_headers.asset_update, true, 'and told to update assets')
        assert.equal(activeQuest(stale), undefined)

        const current = fixture()
        saveParty(current, leaderOf(1))
        assert.equal(code(await startFrom(current, '1.4.358')), 1, 'the patched version may enter')

        // 不带 res_ver 头时服务端无从判断，按既有语义放行——测试时别误以为塔坏了。
        const blind = fixture()
        saveParty(blind, leaderOf(1))
        assert.notEqual(code(await startFrom(blind, null)), 4050)
    } finally {
        version.getPatchManifest = original
    }
})
