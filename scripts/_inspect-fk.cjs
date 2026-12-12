const path = require("path")
process.env.DATA_DIR = "D:/dsh-work/tmp/spdiff/.database"
const repo = "D:/dsh-work/repos/startpoint-cn"
const db = require(path.join(repo, "out/data/db.js")).getDb()
console.log("FK on players:", JSON.stringify(db.prepare("PRAGMA foreign_key_list(players)").all()))
console.log("account tables:", JSON.stringify(db.prepare("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE '%account%'").all()))
