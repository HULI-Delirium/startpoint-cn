#!/usr/bin/env node
'use strict'
// 重逢塔（700102）上线前自检：编译 → 部署自检（含 --runtime 真代码校验）→ 相关用例。
// 在部署根里跑，一条命令给出 go / no-go；手工验收（客户端）另见 handoff §12。
//
//   node tools/run-reunion-preflight.cjs                 # 编译 + 自检 + 用例
//   node tools/run-reunion-preflight.cjs --skip-build    # 已经编译过，只跑自检 + 用例
//   node tools/run-reunion-preflight.cjs --skip-tests    # 只编译 + 自检（部署根上没有 tests/ 时也用这个）
//   node tools/run-reunion-preflight.cjs --root D:/startpoint-cn-test
const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')

const args = process.argv.slice(2)
const flag = name => args.includes(name)
const value = name => {
    const index = args.indexOf(name)
    return index >= 0 ? args[index + 1] : null
}
const root = path.resolve(value('--root') || path.join(__dirname, '..'))
const skipBuild = flag('--skip-build')
const skipTests = flag('--skip-tests')

// tsc 在这个仓库上会吃掉 2GB 以上堆：默认 node 堆必然 OOM。
const env = { ...process.env, NODE_OPTIONS: process.env.NODE_OPTIONS || '--max-old-space-size=8192' }

const results = []
function step(name, command, commandArgs, options = {}) {
    const started = Date.now()
    process.stdout.write(`\n[preflight] ${name} …\n`)
    const run = spawnSync(command, commandArgs, {
        cwd: root, env, stdio: options.quiet ? ['ignore', 'pipe', 'pipe'] : 'inherit',
        encoding: 'utf8',
        // 只有 npx 这种批处理才需要 shell；node 的绝对路径带空格，走 shell 会被切碎。
        shell: process.platform === 'win32' && command === 'npx',
    })
    const ok = run.status === 0
    const seconds = ((Date.now() - started) / 1000).toFixed(1)
    results.push({ name, ok, seconds, status: run.status })
    process.stdout.write(`[preflight] ${ok ? 'ok' : 'FAIL'} ${name}（${seconds}s）\n`)
    if (!ok && options.quiet) {
        process.stdout.write(`${(run.stdout || '').split('\n').slice(-25).join('\n')}\n`)
        process.stdout.write(`${(run.stderr || '').split('\n').slice(-15).join('\n')}\n`)
    }
    return ok
}

function main() {
    if (!fs.existsSync(path.join(root, 'assets', 'asset-patch', 'manifest.json'))) {
        console.error(`[preflight] ${root} 不像部署根：缺 assets/asset-patch/manifest.json`)
        process.exit(2)
    }

    const buildOk = skipBuild || step('tsc（8GB 堆）', 'npx', ['tsc'])

    const verifyArgs = ['tools/verify-reunion-deployment.cjs', '--root', root, '--runtime']
    const verifyOk = buildOk && fs.existsSync(path.join(root, 'out', 'lib', 'version.js'))
        ? step('部署自检 + 真实代码校验', process.execPath, verifyArgs)
        : buildOk && step('部署自检（无 out/，跳过 --runtime）', process.execPath,
            ['tools/verify-reunion-deployment.cjs', '--root', root])

    const suites = ['tests/abyss-reunion-tower.test.cjs', 'tests/abyss-reunion-revision.test.cjs',
        'tests/abyss-reunion-inspect.test.cjs', 'tests/rush-battle-roster.test.cjs'].filter(file => fs.existsSync(path.join(root, file)))
    const testsOk = skipTests || suites.length === 0
        || step(`用例 ${suites.length} 个文件`, process.execPath, ['--test', ...suites])

    if (!skipTests && suites.length === 0) {
        process.stdout.write('[preflight] 部署根没有 tests/，跳过用例（--skip-tests 可显式跳过）\n')
    }

    process.stdout.write('\n[preflight] —— 汇总 ——\n')
    for (const item of results) process.stdout.write(`  ${item.ok ? 'ok  ' : 'FAIL'}  ${item.name}（${item.seconds}s）\n`)
    const failed = results.filter(item => !item.ok)
    if (failed.length) {
        process.stdout.write('\n[preflight] no-go：先修上面标 FAIL 的项，再看 handoff §12 步 3–9 的客户端验收\n')
        process.exit(1)
    }
    process.stdout.write('\n[preflight] go：服务端侧就绪。接着按 handoff §12 步 3–9 做客户端验收，并记下 §12.1 那六项\n')
}

main()
