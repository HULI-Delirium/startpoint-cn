#!/usr/bin/env node
/**
 * 深渊连战「重逢」(700102) 部署自检 —— 在**部署根目录**上跑，不连数据库、不连网络。
 *
 *   node tools/verify-reunion-deployment.cjs [--root <仓库根>] [--json]
 *   node tools/verify-reunion-deployment.cjs --runtime [--manifest <清单>]
 *
 * `--runtime` 额外做一次**真实代码**验证：把 `getPatchManifest()` 换成清单文件后调用
 * 编译产物里的 `getAbyssTowerResetRevision(700102)`——指纹格式/同值只要有一处不对，
 * 它抛的是异常而不是警告，第一次读塔就崩，纯静态检查看不出来。
 *
 * 退出码：0 全部通过（或只有 pending 项）；1 有 fail。
 *
 * 为什么需要它：重逢塔的任务行不在受审表 `assets/rush_event_quest.json` 里，
 * 而是服务端自己的 `assets/abyss-reunion/abyss_reunion_quests.json`，由
 * `src/lib/abyss-reunion-quests.ts` 在运行时注入。少拷一个文件、或者把行写回
 * 受审表，都不会在启动时报错，只会在玩家进塔时才失败——所以先跑这个。
 */
'use strict'
const fs = require('node:fs')
const path = require('node:path')

const args = process.argv.slice(2)
const rootArg = args.includes('--root') ? args[args.indexOf('--root') + 1] : process.cwd()
const asJson = args.includes('--json')
const runtime = args.includes('--runtime')
const manifestArg = args.includes('--manifest') ? args[args.indexOf('--manifest') + 1] : null
const root = path.resolve(rootArg)

const results = []
const add = (level, name, detail) => results.push({ level, name, detail })
const ok = (name, detail) => add('ok', name, detail)
const fail = (name, detail) => add('fail', name, detail)
const pending = (name, detail) => add('pending', name, detail)

function readJson(rel) {
    const file = path.join(root, rel)
    if (!fs.existsSync(file)) throw new Error(`缺文件 ${rel}`)
    return JSON.parse(fs.readFileSync(file, 'utf8'))
}

function readEnv() {
    const out = {}
    const file = path.join(root, '.env')
    if (!fs.existsSync(file)) return out
    for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
        const m = line.match(/^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$/)
        if (!m) continue
        out[m[1]] = m[2].replace(/^["']|["']$/g, '')
    }
    return out
}

function compareVersion(a, b) {
    const pa = String(a).split('.').map(Number)
    const pb = String(b).split('.').map(Number)
    for (let i = 0; i < 3; i++) {
        const d = (pa[i] || 0) - (pb[i] || 0)
        if (d) return d
    }
    return 0
}


const EVENT = 700102
const ROUNDS = 30

// ---------------------------------------------------------------- 自有数据
let leaders = null
try {
    leaders = readJson('assets/abyss-reunion/abyss_reunion_leaders.json')
    const rounds = Object.keys(leaders.leaders || {})
    const ids = new Set(rounds.map(r => leaders.leaders[r].character_id))
    const missingBan = []
    for (const r of rounds) {
        const entry = leaders.leaders[r]
        if (!Array.isArray(entry.banned_elements)) missingBan.push(r)
        if (!(entry.hp_yi > 0)) missingBan.push(r)
    }
    if (leaders.event_id !== EVENT) fail('队长表事件号', `期望 ${EVENT}，实际 ${leaders.event_id}`)
    else if (rounds.length !== ROUNDS) fail('队长表层数', `期望 ${ROUNDS}，实际 ${rounds.length}`)
    else if (ids.size !== ROUNDS) fail('队长唯一性', `30 层里只有 ${ids.size} 个不同队长`)
    else if (missingBan.length) fail('队长表字段', `缺 banned_elements/hp_yi：${missingBan.join(',')}`)
    else ok('队长表', `${ROUNDS} 层，队长互不重复，每层有封锁与血量`)
} catch (error) {
    fail('队长表', error.message)
}

try {
    const quests = readJson('assets/abyss-reunion/abyss_reunion_quests.json')
    const ids = Object.keys(quests.quests || {})
    const expected = Array.from({ length: ROUNDS }, (_, i) => String(EVENT * 1000 + i + 1))
    const missing = expected.filter(id => !ids.includes(id))
    const extra = ids.filter(id => !expected.includes(id))
    const bad = []
    if (quests.event_id !== EVENT) bad.push(`event_id=${quests.event_id}`)
    if (quests.folder_id !== 1) bad.push(`folder_id=${quests.folder_id}`)
    if (quests.rounds !== ROUNDS) bad.push(`rounds=${quests.rounds}`)
    for (const id of expected.slice(0, ids.length ? 1 : 0)) {
        const row = quests.quests[id] || {}
        for (const key of ['rushEventId', 'rushEventFolderId', 'rushEventRound', 'rankPointReward', 'characterExpReward', 'manaReward', 'poolExpReward']) {
            if (row[key] === undefined) bad.push(`${id} 缺 ${key}`)
        }
        if (row.rushEventId !== EVENT) bad.push(`${id} rushEventId=${row.rushEventId}`)
    }
    if (missing.length) fail('自有任务表', `缺 ${missing.length} 层：${missing.slice(0, 3).join(',')}…`)
    else if (extra.length) fail('自有任务表', `多出意外层：${extra.slice(0, 3).join(',')}`)
    else if (bad.length) fail('自有任务表行结构', bad.slice(0, 4).join('；'))
    else ok('自有任务表', `${ROUNDS} 行，行结构与 700100 模板一致`)
} catch (error) {
    fail('自有任务表', error.message)
}

// ---------------------------------------------------------------- 受审表不得被污染
try {
    const reviewed = readJson('assets/rush_event_quest.json')
    const row = Object.keys(reviewed).filter(id => id.startsWith(String(EVENT)))
    if (row.length) fail('受审任务表', `被写入了 ${row.length} 行 700102 数据；受审表是 sha256 锁死的，会让 700099/700100 的内容定义全部失配`)
    else ok('受审任务表', '未包含 700102 行（正确；该文件被内容目录 sha256 锁死）')
} catch (error) {
    fail('受审任务表', error.message)
}

// ---------------------------------------------------------------- 共享表追加项
try {
    const folder = readJson('assets/rush_event_quest_folder.json')
    const entry = folder[String(EVENT)]
    if (!entry) fail('任务文件夹表', `缺 ${EVENT}`)
    else if (!Array.isArray(entry['1']) || entry['1'].length === 0) fail('任务文件夹表', `folder 1 奖励为空`)
    else ok('任务文件夹表', `folder 1 有 ${entry['1'].length} 项奖励`)
} catch (error) {
    fail('任务文件夹表', error.message)
}

try {
    const rogue = readJson('assets/rogue_event.json')
    const entry = (rogue.events || rogue)[String(EVENT)]
    if (!entry) fail('连战事件表', `缺 ${EVENT}；没有它 getRushEventFolderMaxRounds 会退回两关默认`)
    else if (Number(entry.rounds) !== ROUNDS) fail('连战事件表', `rounds=${entry.rounds}，期望 ${ROUNDS}`)
    else ok('连战事件表', `rounds=${ROUNDS}`)
} catch (error) {
    fail('连战事件表', error.message)
}

// ---------------------------------------------------------------- 构建产物
try {
    const file = path.join(root, 'out/lib/abyss-reunion-quests.js')
    if (!fs.existsSync(file)) fail('构建产物', '缺 out/lib/abyss-reunion-quests.js —— 先跑 tsc')
    else {
        const src = path.join(root, 'src/lib/abyss-reunion-quests.ts')
        if (fs.existsSync(src) && fs.statSync(src).mtimeMs > fs.statSync(file).mtimeMs) {
            fail('构建产物', 'src 比 out 新，构建产物已过期')
        } else ok('构建产物', 'out/lib/abyss-reunion-quests.js 存在且不旧于源码')
    }
} catch (error) {
    fail('构建产物', error.message)
}

// ---------------------------------------------------------------- 补丁链
let manifest = null
try {
    manifest = readJson('assets/asset-patch/manifest.json')
} catch (error) {
    fail('补丁清单', error.message)
}
if (manifest) {
    const entry = (manifest.patches || []).find(p => p.id && String(p.id).includes('abyss-reunion'))
    if (!entry) pending('补丁清单', '还没有 reunion 条目（客户端入口要先发布资源包才可见）')
    else {
        const active = path.join(root, 'assets/asset-patch/active')
        const onDisk = fs.existsSync(active) ? new Set(fs.readdirSync(active).filter(n => n.endsWith('.zip'))) : new Set()
        if (!onDisk.has(entry.archive)) fail('补丁清单', `条目已登记但 active/ 里没有 ${entry.archive}`)
        else ok('补丁清单', `${entry.id} v${entry.version}（depends_on ${entry.depends_on}），压缩包在位`)
    }
    // 客户端下载地址：没进白名单的包会按 CDN_BASE_URL 拼，而 CDN 上没有我们这条边
    // → 客户端 404 → 弹「发生了意想不到的错误」（2026-11-15 全服事故就是这个）。
    if (entry) {
        const env = readEnv()
        const archive = entry.archive
        const base = env.LOCAL_PATCH_BASE_URL
        const after = env.LOCAL_PATCH_AFTER
        const listed = (env.LOCAL_PATCH_FILES || '').split(',').map(s => s.trim()).filter(Boolean)
        const covered = listed.includes(archive) || (after && compareVersion(entry.version, after) > 0)
        if (!base) fail('补丁下发地址', `没有 LOCAL_PATCH_BASE_URL：客户端会去 CDN_BASE_URL 取 ${archive}，CDN 上没有这条边 → 404 → 登录弹错。在 .env 加 LOCAL_PATCH_BASE_URL="http://<测试服IP>:18001/patch/cn"`)
        else if (!covered) fail('补丁下发地址', `有 LOCAL_PATCH_BASE_URL 但白名单没覆盖：把 ${archive} 加进 LOCAL_PATCH_FILES，或设 LOCAL_PATCH_AFTER="${entry.depends_on}"`)
        else ok('补丁下发地址', `LOCAL_PATCH_BASE_URL=${base}，${listed.includes(archive) ? '文件名在白名单里' : `LOCAL_PATCH_AFTER=${after}`}`)
    }

    const markers = manifest.patches || []
    const resetEntry = markers.find(p => p.rush_tower_resets && p.rush_tower_resets[`rush:${EVENT}`])
    if (!resetEntry) pending('重置标记', `清单里没有 rush_tower_resets["rush:${EVENT}"]：该塔不会被重置（新塔无害），但逐层纪录入口要 revision 非空，发布前必须补（用 tools/compute_reunion_revision.py 生成）`)
    else {
        const revision = resetEntry.rush_tower_resets[`rush:${EVENT}`]
        const timing = (resetEntry.quest_time_revisions || {})[`rush:${EVENT}`]
        // getAbyssTowerResetRevision 对这两者做严格校验，不合法会在第一次读深渊塔时抛错
        if (!/^[a-f0-9]{64}$/.test(revision)) fail('重置标记', `rush:${EVENT} 的 revision 不是 64 位小写 hex：${revision}`)
        else if (timing !== revision) fail('重置标记', `quest_time_revisions["rush:${EVENT}"] 与 rush_tower_resets 不同值，启动后读塔会抛 "Invalid tower reset marker"`)
        else ok('重置标记', `rush:${EVENT} = ${revision.slice(0, 16)}…（两处同值）`)
    }
}

// ---------------------------------------------------------------- 运行时验证（可选）
// 静态检查只能确认「字段格式对」，确认不了「这套代码真的接受它」。
if (runtime) {
    const manifestFile = manifestArg ? path.resolve(manifestArg) : path.join(root, 'assets/asset-patch/manifest.json')
    try {
        const staged = JSON.parse(fs.readFileSync(manifestFile, 'utf8'))
        const version = require(path.join(root, 'out/lib/version.js'))
        version.getPatchManifest = () => staged
        const tower = require(path.join(root, 'out/data/domains/abyss-tower-progress.js'))
        const revision = tower.getAbyssTowerResetRevision(EVENT)
        const declared = (staged.patches || []).map(p => (p.rush_tower_resets || {})[`rush:${EVENT}`]).filter(Boolean).pop()
        if (revision === null) pending('运行时校验', `getAbyssTowerResetRevision(${EVENT}) 返回 null（清单没声明指纹，进塔不会被重置）`)
        else if (revision !== declared) fail('运行时校验', `真实代码算出的指纹 ${revision} 与清单声明 ${declared} 不一致`)
        else ok('运行时校验', `真实代码接受该指纹：getAbyssTowerResetRevision(${EVENT}) = ${revision.slice(0, 16)}…`)
    } catch (error) {
        fail('运行时校验', `真实代码拒绝该清单：${String(error && error.message || error).split('\n')[0]}`)
    }
}

// ---------------------------------------------------------------- 输出
const failures = results.filter(r => r.level === 'fail')
if (asJson) {
    console.log(JSON.stringify({ root, event: EVENT, ok: results.filter(r => r.level === 'ok').length, results, failures: failures.length }, null, 2))
} else {
    const icon = { ok: '[ok]  ', fail: '[FAIL]', pending: '[todo]' }
    console.log(`部署根：${root}`)
    for (const r of results) console.log(`${icon[r.level]} ${r.name}：${r.detail}`)
    console.log(failures.length ? `\n${failures.length} 项失败` : '\n自检通过')
}
process.exit(failures.length ? 1 : 0)
