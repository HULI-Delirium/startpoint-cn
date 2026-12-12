'use strict'
/**
 * 深渊连战「重逢」(700102) 时间指纹校验。
 *
 * 为什么要单测这一层：`getAbyssTowerResetRevision` 对
 * `rush_tower_resets[key]` / `quest_time_revisions[key]` 做强制校验，不合法时**抛异常**，
 * 不是返回 null。也就是说清单里填错一个字符，玩家不是"看到旧数据"，而是第一次点进塔
 * 就报错。这些分支必须在发版前就跑过，而不是等测试服。
 *
 * 做法：把 `getPatchManifest()` 换成测试里的清单（生产清单没装这条补丁），
 * 然后调用编译产物里的真实函数。
 */
const test = require('node:test')
const assert = require('node:assert')

const EVENT = 700102
const REVISION = '7376b388211bbc0d5ccd1a832864cd950210765e8018b6cfacd8ff357a72b1f8'

const version = require('../out/lib/version.js')
let manifest = { cdn_version: '1.4.356', patches: [] }
version.getPatchManifest = () => manifest

const timeRevision = require('../out/lib/abyss-time-revision.js')
const towerProgress = require('../out/data/domains/abyss-tower-progress.js')
const { QuestCategory } = require('../out/lib/types/quest.js')

function originalManifest() {
    // 以真实清单为基线，再逐条替换 reunion 条目，避免把别的补丁搞丢。
    return JSON.parse(require('node:fs').readFileSync(
        require('node:path').join(__dirname, '..', 'assets', 'asset-patch', 'manifest.json'), 'utf8'))
}

function withEntry(patch) {
    manifest = originalManifest()
    manifest.patches = (manifest.patches || []).filter(item => !String(item.id || '').startsWith('abyss-reunion-tower'))
    manifest.patches.push(patch)
    return manifest
}

function reunionPatch(overrides = {}) {
    return {
        id: 'abyss-reunion-tower-1.4.358',
        type: 'patch',
        version: '1.4.358',
        depends_on: '1.4.356',
        enabled: true,
        rush_tower_resets: { [`rush:${EVENT}`]: REVISION },
        quest_time_revisions: { [`rush:${EVENT}`]: REVISION },
        ...overrides,
    }
}

test('a well-formed marker is accepted and resolves to the declared fingerprint', () => {
    withEntry(reunionPatch())
    assert.strictEqual(towerProgress.getAbyssTowerResetRevision(EVENT), REVISION)
    assert.strictEqual(timeRevision.getAbyssTimeRevision(EVENT), REVISION)
})

test('a marker whose timing fingerprint differs throws instead of silently ignoring', () => {
    withEntry(reunionPatch({ quest_time_revisions: { [`rush:${EVENT}`]: '0'.repeat(64) } }))
    assert.throws(() => towerProgress.getAbyssTowerResetRevision(EVENT),
        /Invalid tower reset marker/)
})

test('a marker that is not a 64-char lowercase hex throws', () => {
    withEntry(reunionPatch({
        rush_tower_resets: { [`rush:${EVENT}`]: 'not-a-hash' },
        quest_time_revisions: { [`rush:${EVENT}`]: 'not-a-hash' },
    }))
    assert.throws(() => towerProgress.getAbyssTowerResetRevision(EVENT),
        /Invalid tower reset marker/)
})

test('a disabled patch does not declare the fingerprint', () => {
    withEntry(reunionPatch({ enabled: false }))
    assert.strictEqual(towerProgress.getAbyssTowerResetRevision(EVENT), null)
    assert.strictEqual(timeRevision.isStaleAbyssClient(QuestCategory.RUSH_EVENT, 700102001, '1.4.356'), false)
})

test('with the fingerprint published, a 1.4.356 client is stale and a 1.4.358 one is current', () => {
    withEntry(reunionPatch())
    assert.strictEqual(timeRevision.getAbyssTimeRevisionAtVersion('1.4.356', EVENT), null)
    assert.strictEqual(timeRevision.getAbyssTimeRevisionAtVersion('1.4.358', EVENT), REVISION)
    assert.strictEqual(timeRevision.isStaleAbyssClient(QuestCategory.RUSH_EVENT, 700102001, '1.4.356'), true)
    assert.strictEqual(timeRevision.isStaleAbyssClient(QuestCategory.RUSH_EVENT, 700102001, '1.4.358'), false)
})

test('the first tower keeps its own declared fingerprint', () => {
    withEntry(reunionPatch())
    const first = version.getPatchManifest().patches
        .map(patch => (patch.quest_time_revisions || {})['rush:700099'])
        .filter(Boolean).pop()
    assert.strictEqual(towerProgress.getAbyssTowerResetRevision(700099), first)
})
