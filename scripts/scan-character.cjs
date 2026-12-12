#!/usr/bin/env node
/**
 * 只读扫描：查某个角色 id 被哪些存档拥有，并顺带标出库里不存在于服务器内容表的“幽灵角色 id”。
 *
 *   node scripts\scan-character.cjs 263002
 *   node scripts\scan-character.cjs --phantom
 *   node scripts\scan-character.cjs 263002 --out owners.json
 *
 * 只读，不写库。优先用 Node 自带的 node:sqlite，失败再回落 better-sqlite3。
 *
 * 输出：
 *   owners       拥有该角色的存档（player / 账号 / 昵称 / 养成字段 / 最后登录）
 *   phantom_ids  库里出现、但服务器内容表 assets/character.json 里没有的角色 id
 *                （--phantom 时只输出这一段）
 */
"use strict";

const fs = require("node:fs");
const path = require("node:path");

function openDb(dbPath) {
	try {
		const { DatabaseSync } = require("node:sqlite");
		const db = new DatabaseSync(dbPath, { readOnly: true });
		return {
			all: (sql, params = []) => db.prepare(sql).all(...params),
			get: (sql, params = []) => db.prepare(sql).get(...params),
			close: () => db.close(),
		};
	} catch (e) {
		const BetterSqlite3 = require("better-sqlite3");
		const db = new BetterSqlite3(dbPath, { readonly: true, fileMustExist: true });
		return {
			all: (sql, params = []) => db.prepare(sql).all(...params),
			get: (sql, params = []) => db.prepare(sql).get(...params),
			close: () => db.close(),
		};
	}
}

function loadContentCharacterIds() {
	// 服务端内容表；缺这个文件就跳过幽灵检测，不报错。
	const candidates = [
		path.join(__dirname, "..", "assets", "character.json"),
		path.join(__dirname, "..", "out", "assets", "character.json"),
	];
	for (const p of candidates) {
		try {
			const raw = JSON.parse(fs.readFileSync(p, "utf8"));
			const ids = new Set(Object.keys(raw).map((k) => Number(k)).filter((n) => Number.isFinite(n)));
			if (ids.size > 0) return { ids, from: p };
		} catch {
			/* 下一个候选 */
		}
	}
	return { ids: null, from: null };
}

function main() {
	const argv = process.argv.slice(2);
	const outIdx = argv.indexOf("--out");
	const outFile = outIdx >= 0 ? argv[outIdx + 1] : null;
	const positional = argv.filter((a, i) => {
		if (outIdx >= 0 && (i === outIdx || i === outIdx + 1)) return false;
		return !a.startsWith("--");
	});
	const phantomOnly = argv.includes("--phantom");
	const charId = positional.length > 0 ? Number(positional[0]) : null;

	if (!phantomOnly && !Number.isFinite(charId)) {
		console.error("usage: node scripts\\scan-character.cjs <characterId> [--out file]");
		console.error("       node scripts\\scan-character.cjs --phantom");
		process.exit(2);
	}

	const dbPath = process.env.WDFP_DB || path.join(__dirname, "..", ".database", "wdfp_data.db");
	if (!fs.existsSync(dbPath)) {
		console.error("db not found: " + dbPath);
		process.exit(2);
	}

	const db = openDb(dbPath);
	const result = { dbPath, scannedAt: new Date().toISOString() };

	if (Number.isFinite(charId)) {
		result.characterId = charId;
		result.owners = db.all(
			`SELECT pc.player_id            AS player_id,
			        p.name                  AS player_name,
			        p.account_id            AS account_id,
			        a.username              AS login_name,
			        p.last_login_time       AS last_login_time,
			        p.tutorial_step         AS tutorial_step,
			        pc.evolution_level      AS evolution_level,
			        pc.mana_board_index     AS mana_board_index,
			        pc.over_limit_step      AS over_limit_step,
			        pc.exp                  AS exp,
			        pc.stack                AS stack,
			        pc.join_time            AS join_time,
			        pc.update_time          AS update_time
			   FROM players_characters pc
			   JOIN players p  ON p.id = pc.player_id
			  LEFT JOIN accounts a ON a.id = p.account_id
			  WHERE pc.id = ?
			  ORDER BY p.last_login_time DESC`,
			[charId],
		);
		result.ownerCount = result.owners.length;
		result.duplicateRows = db.all(
			`SELECT player_id, COUNT(*) AS n FROM players_characters WHERE id = ? GROUP BY player_id HAVING n > 1`,
			[charId],
		);
	}

	const content = loadContentCharacterIds();
	result.contentSource = content.from;
	if (content.ids) {
		const rows = db.all(`SELECT id, COUNT(*) AS players FROM players_characters GROUP BY id`);
		result.phantom_ids = rows
			.filter((r) => !content.ids.has(Number(r.id)))
			.map((r) => ({ id: Number(r.id), players: Number(r.players) }));
	} else {
		result.phantom_ids = null;
		result.phantomNote = "assets/character.json 没找到，跳过幽灵 id 检测";
	}

	db.close();

	const text = JSON.stringify(result, null, 2);
	if (outFile) {
		fs.writeFileSync(outFile, text, "utf8");
		// 控制台只回纯 ASCII，避免 PowerShell 转码破坏文件
		const ascii = {
			ok: true,
			out: outFile,
			characterId: result.characterId ?? null,
			ownerCount: result.ownerCount ?? null,
			phantomCount: result.phantom_ids ? result.phantom_ids.length : null,
			contentSource: result.contentSource,
		};
		console.log(JSON.stringify(ascii));
		return;
	}
	console.log(text);
}

main();
