// Restore an exported save snapshot into a scratch DB and dump the /load payload.
// Usage: node _dump-load.cjs <save.json> <playerId> <out.json>
const fs = require("fs")
const path = require("path")

const repo = "D:/dsh-work/repos/startpoint-cn"
const [savePath, playerIdText, outPath] = process.argv.slice(2)
const playerId = Number(playerIdText)

const snapshotJson = JSON.parse(fs.readFileSync(savePath, "utf8"))
const snapshots = require(path.join(repo, "out/data/snapshots/player-snapshot.js"))
const dbModule = require(path.join(repo, "out/data/db.js"))
const playerData = require(path.join(repo, "out/data/utils/player-data.js"))

const db = dbModule.getDb()

// The import path requires the destination player row to exist; create a stub
// carrying the snapshot's account, then let restore write the real values.
const playerTable = snapshotJson.data.tables.players
const accountColumn = playerTable.columns.indexOf("account_id")
const accountId = Number(playerTable.rows[0][accountColumn])

function stubRow(table, overrides) {
  const columns = db.prepare(`PRAGMA table_info(${table})`).all()
  const names = []
  const values = []
  for (const column of columns) {
    if (Object.prototype.hasOwnProperty.call(overrides, column.name)) {
      names.push(column.name); values.push(overrides[column.name]); continue
    }
    if (column.dflt_value !== null || column.pk || !column.notnull) continue
    names.push(column.name)
    values.push(String(column.type).toUpperCase().includes("TEXT") ? "" : 0)
  }
  db.prepare(`INSERT INTO ${table} (${names.join(",")}) VALUES (${names.map(() => "?").join(",")})`).run(...values)
}

if (!db.prepare("SELECT id FROM accounts WHERE id = ?").get(accountId)) {
  stubRow("accounts", { id: accountId })
  console.log("stub account created:", accountId)
}

const existing = db.prepare("SELECT id FROM players WHERE id = ?").get(playerId)
if (!existing) {
  const columns = db.prepare("PRAGMA table_info(players)").all()
  const names = ["id", "account_id"]
  for (const column of columns) {
    if (names.includes(column.name)) continue
    if (column.dflt_value !== null || column.pk || !column.notnull) continue
    names.push(column.name)
  }
  const values = names.map((name) => {
    if (name === "id") return playerId
    if (name === "account_id") return accountId
    const type = String(columns.find((c) => c.name === name).type).toUpperCase()
    return type.includes("TEXT") ? "" : 0
  })
  db.prepare(`INSERT INTO players (${names.join(",")}) VALUES (${names.map(() => "?").join(",")})`).run(...values)
  console.log("stub player created, account", accountId)
}

const restored = snapshots.restorePlayerSaveSnapshotV2Sync(snapshotJson, playerId, { includeArchiveHistory: true })
console.log("restored:", JSON.stringify(restored).slice(0, 400))

const payload = playerData.getClientSerializedData(playerId, {})
if (payload === null) {
  console.error("no payload")
  process.exit(3)
}
fs.writeFileSync(outPath, JSON.stringify(payload, null, 1), "utf8")
console.log("payload bytes:", Buffer.byteLength(JSON.stringify(payload), "utf8"))
console.log("top keys:", Object.keys(payload).join(","))
