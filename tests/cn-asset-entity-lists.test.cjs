'use strict'
// The CDN has two path-list layouts: `EntityLists` (old cn_cdn) and `entities`
// (cn_cdn_new, which also needs a `files/` recovery base).  The server picks one
// by probing the directory, and that probe must match the name exactly: on a
// case-insensitive volume `existsSync("EntityLists")` is true for a directory
// actually named `entities`, so the server advertised `.../EntityLists/10939-*.csv`
// while the mirror only served `.../entities/...`; the client then 404s in the
// post-download sufficiency check and loops back to the title screen.
//
// These cases pin the advertised paths for each layout against the real exported
// `getVersionInfo`, in child processes because the CDN root is resolved once at
// module load.  On a filesystem whose existsSync is already case sensitive the
// old code passed too — the assertions pin the output, not the platform quirk.
const test = require('node:test'), assert = require('node:assert/strict')
const fs = require('node:fs'), os = require('node:os'), path = require('node:path')
const { execFileSync } = require('node:child_process')

const compiled = path.join(__dirname, '..', 'out', 'routes', 'cn', 'asset.js')
const skip = fs.existsSync(compiled) ? false : 'compiled out/routes/cn/asset.js is missing (run: npx tsc)'

function layout(dirNames) {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), 'cn-asset-layout-'))
    for (const name of dirNames) fs.mkdirSync(path.join(root, 'cn', name), { recursive: true })
    return root
}

function versionInfo(cdnRoot) {
    const script = `
        const asset = require(${JSON.stringify(compiled)})
        process.stdout.write(JSON.stringify(asset.getVersionInfo('https://cdn.example/patch/cn', 0, 'android')))
    `
    const env = { ...process.env, CDN_DIR: cdnRoot, GAME_ROUTINE_LOGS: 'off', GAME_VERBOSE_LOGS: 'false' }
    const out = execFileSync(process.execPath, ['-e', script], { env, encoding: 'utf8' })
    return JSON.parse(out.slice(out.indexOf('{')).trim())
}

test('a lowercase `entities` layout is advertised exactly, never EntityLists', { skip }, () => {
    const info = versionInfo(layout(['entities']))
    assert.equal(info.files_list, 'https://cdn.example/patch/cn/entities/10939-android_medium.csv')
    assert.equal(info.base_url, 'https://cdn.example/patch/cn/entities/files/')
})

test('an `EntityLists` layout keeps the old path-list location and has no files/ base', { skip }, () => {
    const info = versionInfo(layout(['EntityLists']))
    assert.equal(info.files_list, 'https://cdn.example/patch/cn/EntityLists/10939-android_medium.csv')
    assert.equal(info.base_url, 'https://cdn.example/patch/cn/EntityLists/')
})

test('iOS devices request the ios path list from the same directory', { skip }, () => {
    const root = layout(['entities'])
    const script = `
        const asset = require(${JSON.stringify(compiled)})
        process.stdout.write(JSON.stringify(asset.getVersionInfo('https://cdn.example/patch/cn', 0, 'ios')))
    `
    const env = { ...process.env, CDN_DIR: root, GAME_ROUTINE_LOGS: 'off', GAME_VERBOSE_LOGS: 'false' }
    const out = execFileSync(process.execPath, ['-e', script], { env, encoding: 'utf8' })
    const info = JSON.parse(out.slice(out.indexOf('{')).trim())
    assert.equal(info.files_list, 'https://cdn.example/patch/cn/entities/10939-ios_medium.csv')
})
