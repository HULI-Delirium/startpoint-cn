#!/usr/bin/env python3
"""深渊连战：重逢(700102) 30 层逐层关卡解析 —— 设计表 Boss ID → field。

设计表 `Boss ID(可选)` 列有三类人工写法,本脚本逐类还原成可落表的 field:

1. field 直填        `main_10_11_4` 等,值本身就是 master/field_data 的键;
2. 数字 Boss ID      `1002004` 等,反查 quest 表(每个候选都带 orderedmap 路径与
                     行内 field,多候选全列并给打分依据);
3. Boss 代号/来源参考 `stella_copy_boss_single`(其实是 general_boss 代号,不是 field)
                     与 `1 / 9`(幻想连战 mode15 的「来源关卡/阶段」),先按代号或
                     中文名反查所有承载该 boss 的 field,再按证据打分选最贴近设计表
                     Boss 名称的一层。

输出 `out/abyss-reunion/floor-plan.json`:30 项数组,每项

    {round, quest_id, leader_character_id, boss_label, boss_ref, field, bosses,
     thumb, level, norm, thumbnail_evidence, resolution, [candidates],
     [resolution_detail], [unresolved_reason]}

resolution ∈ key | numeric-id | name。

约定(与 700099 参考产物对齐):
- level 用 `wf_rogue_build.resolve_level` 按 ramp(80/90/100)三段落档,即实际可用的
  敌等级;官方源关卡的等级保留在 `thumbnail_evidence.source_level`。
- norm 统一 [1.0, 1.0]:700102 的血量走设计表 `Boss总血量(亿)`(见
  abyss_reunion_leaders.json 的 hp_yi),本表不做数值归一。
- bosses/thumb/thumbnail_evidence 全部来自 store 实表,不凭空拼。

数据来源:WF_TARGET_STORE 指向的 master 视图(默认 1.4.131 基线
D:/dsh-work/store-131/production/upload)。不修改 wf_rogue_build.py。

用法:
    python -B wf_abyss_reunion_floors.py --check
    python -B wf_abyss_reunion_floors.py --emit
    python -B wf_abyss_reunion_floors.py --emit --store D:/dsh-work/store-131/production/upload
    python -B wf_abyss_reunion_floors.py --check --design docs/systems/abyss-reunion-design-table.xlsx
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys

TOOLS_DIR = pathlib.Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

REPO_ROOT = TOOLS_DIR.parent.parent
DEFAULT_STORE = "D:/dsh-work/store-131/production/upload"
DEFAULT_DESIGN = "docs/systems/abyss-reunion-design-table.xlsx"
DEFAULT_LEADERS = "out/abyss-reunion/abyss_reunion_leaders.json"
DEFAULT_OUT = "out/abyss-reunion"
EVENT_ID = 700102
ROUNDS = 30

# quest 类别优先级:越靠前越像「一场正式 boss 战」。
CAT_RANK = {
    "boss_battle": 0,
    "world_story_boss": 1,
    "expert_single": 2,
    "expert_multi": 3,
    "world_story": 4,
    "ex": 5,
    "main": 6,
}


# ---------------------------------------------------------------- 数据装载

def _ensure_store(store: str) -> str:
    """把 WF_TARGET_STORE 固定到明确的 master 视图,避免读到别的 store。"""
    if store:
        os.environ["WF_TARGET_STORE"] = store
    elif not os.environ.get("WF_TARGET_STORE") and pathlib.Path(DEFAULT_STORE).exists():
        os.environ["WF_TARGET_STORE"] = DEFAULT_STORE
    return os.environ.get("WF_TARGET_STORE", "")


def load_master():
    import wf_quest_lib as q
    import wf_boss as wb
    import wf_rogue_build as R

    fd = R._tbl(R.FIELD_DATA_T)
    zone = R._tbl(R.ZONE_T)
    gb = R._tbl(R.GENERAL_BOSS)
    sb = R._tbl(R.STANDARD_BOSS)
    gv = R._tbl(R.GENERAL_BOSS_VARIABLE)
    return q, wb, R, fd, zone, gb, sb, gv


def _lvl(value) -> int | None:
    """quest_level_of 有时给字符串档位;统一成 int(or None)以便排序比较。"""
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def row_field(cells: list[str], fd: dict) -> tuple[int | None, str | None]:
    """quest 行里哪一列是 field:取第一个「单元格值 ∈ field_data 键集」的列。

    main/ex/boss_battle/world_story 实测都落在同一逻辑列(物理 index 随类别略有
    偏移),用键集判定比写死 index 稳。
    """
    for i, cell in enumerate(cells):
        if cell in fd:
            return i, cell
    return None, None


def build_quest_index(q, wb, R, fd: dict) -> list[dict]:
    """遍历 wb.QUEST_CATS 全部 quest 表 → 每行的 (类别, 表路径, quest_id, 名称, field)。

    只保留带 field 的行;同一 quest_id 可能在多张表里出现(ex 与 boss_battle 都收),
    所以保留全部候选,交给打分消歧。
    """
    rows: list[dict] = []
    for cat in wb.QUEST_CATS:
        alias, cn, logical = cat[0], cat[1], cat[2]
        try:
            table = q.load_table(logical)
        except Exception as exc:  # 缺表不致命,记录后用
            print(f"[warn] {alias} 表无法读取({logical}): {exc}")
            continue
        for path, raw in wb._leaves(table):
            cells = raw.split(",")
            fidx, field = row_field(cells, fd)
            if not field:
                continue
            try:
                level = _lvl(R.quest_level_of(cells, fidx))
            except Exception:
                level = None
            rows.append({
                "cat": alias,
                "cat_cn": cn,
                "logical": logical,
                "path": "/".join(path),
                "quest_id": cells[0] if cells else "",
                "name": cells[1] if len(cells) > 1 else "",
                "thumb": cells[2] if len(cells) > 2 else "",
                "field": field,
                "level": level,
            })
    return rows


def field_boss_map(fd: dict, zone: dict, R) -> tuple[dict, dict]:
    """field → 单 boss 代号列表。

    注意 field 名与 zone 键并不总是同名:field_data 行 = `地形类型,地形路径,zone 键`,
    真正的战场归 zone[第三列] 管(advent_spirit_beast_dark_5 →
    zone `advent_event_spirit_beast_dark_5`)。所以必须顺着 field_data 行取 zone 键,
    直接 zone[field] 会漏掉整族降臨关。
    """
    f2b: dict[str, list[str]] = {}
    b2f: dict[str, list[str]] = {}
    for field, row in fd.items():
        cells = row.split(",") if isinstance(row, str) else []
        if len(cells) < 3:
            continue
        node = zone.get(cells[2])
        if not isinstance(node, dict):
            bosses = []
        else:
            try:
                bosses = R.zone_single_bosses(node)
            except Exception:
                bosses = []
        f2b[field] = bosses
        for boss in bosses:
            b2f.setdefault(boss, []).append(field)
    return f2b, b2f


# ---------------------------------------------------------------- 解析

def _rank(rec: dict) -> tuple:
    return (CAT_RANK.get(rec["cat"], 9), -(rec["level"] or 0), rec["field"], rec["quest_id"])


def pick_host(cands: list[dict]) -> dict | None:
    """同一 field 的多个官方关卡里选一条代表行(证明这层是谁的封面)。"""
    return sorted(cands, key=_rank)[0] if cands else None


def host_by_field(quests: list[dict]) -> dict[str, list[dict]]:
    idx: dict[str, list[dict]] = {}
    for rec in quests:
        idx.setdefault(rec["field"], []).append(rec)
    return idx


def match_score(rec: dict, label: str, boss_names: dict, f2b: dict,
                drop_names: dict | None = None) -> int:
    """数字 ID 多候选打分:关卡名/Boss 名与设计表中文名一致者优先。

    boss_battle 表的 c1 是关卡序号(1/2/4…),不是名字;中文名在
    docs/quest_drop_table.json 里(八岐大蛇/雷霆树妖…),所以那份表是主证据。
    """
    score = 0
    drop_name = (drop_names or {}).get(rec["quest_id"]) or ""
    for cand in (rec["name"], drop_name):
        if label and cand == label:
            score += 4
        elif label and cand and (label in cand or cand in label):
            score += 2
    for boss in f2b.get(rec["field"], []):
        name = boss_names.get(boss) or ""
        if label and name == label:
            score += 2
        elif label and label in name:
            score += 1
    return score


def resolve_numeric(ref: str, *, quests, f2b, boss_names, label, hint_cat=None,
                    drop_names=None) -> dict:
    hits = [rec for rec in quests if rec["quest_id"] == ref]
    if not hits:
        return {"ok": False, "reason": f"quest 表全类扫描未出现 quest_id={ref}"}
    def key(rec):
        cat = 0 if (hint_cat and rec["cat"] == hint_cat) else 1
        return (cat, -match_score(rec, label, boss_names, f2b, drop_names),
                CAT_RANK.get(rec["cat"], 9), -(rec["level"] or 0), rec["field"])
    hits.sort(key=key)
    best = hits[0]
    return {
        "ok": True,
        "field": best["field"],
        "host": best,
        "candidates": [
            {"category": r["cat"], "orderedmap": r["logical"], "path": r["path"],
             "quest_id": r["quest_id"], "name": r["name"], "field": r["field"],
             "level": r["level"], "drop_table_name": (drop_names or {}).get(r["quest_id"]),
             "score": match_score(r, label, boss_names, f2b, drop_names)}
            for r in hits
        ],
    }


def resolve_boss_code(code: str, *, b2f, hosts, boss_names, label) -> dict:
    """Boss 代号(general_boss 的键)不是 field:反查承载它的所有 field。"""
    fields = sorted(b2f.get(code, []))
    if not fields:
        return {"ok": False, "reason": f"zone 里没有任何 field 承载 boss 代号 {code}"}
    cands = []
    for field in fields:
        host = pick_host(hosts.get(field, []))
        boss_list = b2f.get(field, [])
        cands.append({
            "field": field,
            "host": host,
            "bosses": boss_list,
            "boss_name": (boss_names.get(code) or ""),
        })
    rank = {"exact_field": 0, "exact_boss_identity": 1, "exact_boss_visual_identity": 2,
            "floor_host_quest": 3}

    def key(c):
        h = c["host"] or {}
        return (rank.get((c.get("evidence") or {}).get("source_match"), 5)
                if c.get("evidence") else 5,
                CAT_RANK.get(h.get("cat"), 9), -(h.get("level") or 0), c["field"])
    cands.sort(key=key)
    best = cands[0]
    return {
        "ok": True,
        "field": best["field"],
        "host": best["host"],
        "candidates": [
            {"field": c["field"],
             "category": (c["host"] or {}).get("cat"),
             "orderedmap": (c["host"] or {}).get("logical"),
             "quest_id": (c["host"] or {}).get("quest_id"),
             "name": (c["host"] or {}).get("name"),
             "level": (c["host"] or {}).get("level"),
             "bosses": c["bosses"]}
            for c in cands
        ],
    }


def resolve_source_ref(ref: str, *, wb, q, fd, R, label, boss_names, f2b) -> dict:
    """`1 / 9`、`1 / 1` 这类 mode15 幻想连战来源参考:按 expert_single 的
    (章节, 关卡) 定位源关卡,再用设计表 Boss 中文名核验 zone 里的 boss。"""
    parts = [p.strip() for p in re.split(r"[/／]", ref) if p.strip()]
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        return {"ok": False, "reason": f"来源参考格式无法解析:{ref}"}
    path = (parts[0], parts[1])
    logical = "master/quest/event/expert_single_event_quest.orderedmap"
    table = q.load_table(logical)
    for leaf_path, raw in wb._leaves(table):
        if leaf_path != path:
            continue
        cells = raw.split(",")
        fidx, field = row_field(cells, fd)
        if not field:
            return {"ok": False, "reason": f"expert_single {path} 行内没有 field 列"}
        bosses = f2b.get(field, [])
        names = [boss_names.get(b) or "" for b in bosses]
        hit = any(label and (label in n or n in label) for n in names)
        return {
            "ok": True,
            "field": field,
            "host": {"cat": "expert_single", "cat_cn": "专家单人",
                     "logical": logical, "path": "/".join(leaf_path),
                     "quest_id": cells[0], "name": cells[1],
                     "thumb": cells[2] if len(cells) > 2 else "",
                     "field": field, "level": _lvl(R.quest_level_of(cells, fidx))},
            "bosses": bosses,
            "boss_names": names,
            "name_verified": hit,
            "candidates": [],
        }
    return {"ok": False, "reason": f"expert_single 表里没有 {path} 行"}


# ---------------------------------------------------------------- 主流程

def build_plan(*, store: str, design: str, leaders: str, out_dir: str, emit: bool) -> int:
    _ensure_store(store)
    show = _ensure_store(store)

    import wf_abyss_reunion as AR

    design_path = pathlib.Path(design)
    if not design_path.is_absolute():
        design_path = REPO_ROOT / design_path
    rows = AR.read_rows(design_path)

    leaders_path = pathlib.Path(leaders)
    if not leaders_path.is_absolute():
        leaders_path = REPO_ROOT / leaders_path
    lead_cfg = json.loads(leaders_path.read_text(encoding="utf-8"))
    leaders = lead_cfg.get("leaders", {})

    q, wb, R, fd, zone, gb, sb, gv = load_master()
    print(f"[store] {show}  field_data={len(fd)} zone={len(zone)} "
          f"general_boss={len(gb)} standard_boss={len(sb)}")
    quests = build_quest_index(q, wb, R, fd)
    print(f"[quest] 扫描 {len(wb.QUEST_CATS)} 类 quest 表,带 field 的行 {len(quests)}")
    hosts = host_by_field(quests)
    f2b, b2f = field_boss_map(fd, zone, R)
    boss_names = wb.boss_names()

    print("[asset] 构建封面证据表(field_thumbnail_evidence_map,约 1 分钟)…")
    drop_names: dict[str, str] = {}
    drop_path = REPO_ROOT / "docs/quest_drop_table.json"
    if drop_path.exists():
        try:
            raw_drop = json.loads(drop_path.read_text(encoding="utf-8"))
            drop_names = {str(k): (v.get("name") or "") for k, v in raw_drop.items()
                          if isinstance(v, dict)}
        except (OSError, ValueError) as exc:
            print(f"[warn] quest_drop_table.json 不可用:{exc}")
    print(f"[quest] quest_drop_table 中文名 {len(drop_names)} 条")

    evidence = R.field_thumbnail_evidence_map()
    thumbs = R.field_thumbnail_map()

    plan: list[dict] = []
    failures: list[dict] = []

    for idx, row in enumerate(rows, start=1):
        rnd = AR._as_int(row.get("层")) or idx
        qid = AR._as_int(row.get("关卡ID")) or (EVENT_ID * 1000 + rnd)
        lead = leaders.get(str(rnd)) or {}
        label = str(row.get("Boss名称") or "").strip()
        ref = str(row.get("Boss ID(可选)") or "").strip()
        item = {
            "round": rnd,
            "quest_id": qid,
            "leader_character_id": lead.get("character_id"),
            "boss_label": label,
            "boss_ref": ref,
            "field": None,
            "bosses": [],
            "thumb": None,
            "level": None,
            "norm": [1.0, 1.0],
            "thumbnail_evidence": None,
            "resolution": None,
        }
        detail: dict = {}
        reason: str | None = None
        host = None

        # 设计表里还有 `boss_battle_quest:1020001 八岐大蛇` 这种「表名:ID 名称」写法,
        # 表名前缀同时就是消歧线索(boss_battle 表与 ex 表可能收同一 quest_id)。
        ref_id = ref
        hint_cat: str | None = None
        m_prefix = re.match(r"^([A-Za-z][A-Za-z_]*)\s*[:：]\s*(\d+)", ref)
        if m_prefix:
            prefix = m_prefix.group(1)
            ref_id = m_prefix.group(2)
            hint_cat = prefix[: -len("_quest")] if prefix.endswith("_quest") else prefix

        # ---- 类别 1:值本身就是 field 键
        if ref in fd:
            item["resolution"] = "key"
            item["field"] = ref
            host = pick_host(hosts.get(ref, []))
        # ---- 类别 2:幻想起源 `1 / 9`
        elif re.search(r"\d\s*[/／]\s*\d", ref):
            res = resolve_source_ref(ref, wb=wb, q=q, fd=fd, R=R,
                                     label=label, boss_names=boss_names, f2b=f2b)
            if res["ok"]:
                item["resolution"] = "name"
                item["field"] = res["field"]
                host = res["host"]
                detail = {"source": "expert_single 来源参考", "ref": ref,
                          "boss_names": res["boss_names"],
                          "name_verified": res["name_verified"]}
                if not res["name_verified"]:
                    item["resolution"] = "name"
            else:
                reason = res["reason"]
        # ---- 类别 3:纯数字 Boss ID(含 `表名:ID` 前缀写法)
        elif re.fullmatch(r"\d+", ref_id):
            res = resolve_numeric(ref_id, quests=quests, f2b=f2b,
                                  boss_names=boss_names, label=label, hint_cat=hint_cat,
                                  drop_names=drop_names)
            if res["ok"]:
                item["resolution"] = "numeric-id"
                item["field"] = res["field"]
                host = res["host"]
                item["candidates"] = res["candidates"]
                detail = {"field_bosses": [{"code": b, "name": boss_names.get(b)}
                                           for b in f2b.get(res["field"], [])]}
                if hint_cat:
                    detail["ref_prefix"] = {"prefix": hint_cat, "quest_id": ref_id,
                                            "note": "设计表原文带表名前缀,已按该表优先消歧"}
            else:
                reason = res["reason"]
        # ---- 类别 4:Boss 代号(general_boss/standard_boss 的键),需反查 field
        elif ref in gb or ref in sb or ref in gv:
            res = resolve_boss_code(ref, b2f=b2f, hosts=hosts,
                                    boss_names=boss_names, label=label)
            if res["ok"]:
                item["resolution"] = "name"
                item["field"] = res["field"]
                hosts_ = res["host"]
                item["candidates"] = res["candidates"]
                detail = {"kind": "boss-code", "code": ref,
                          "boss_name": boss_names.get(ref),
                          "field_bosses": [{"code": b, "name": boss_names.get(b)}
                                           for b in f2b.get(res["field"], [])]}
                host = hosts_
            else:
                reason = res["reason"]
        else:
            reason = (f"{ref!r} 既不是 field_data 键、也不是数字 quest_id、"
                      f"也不是 general_boss/standard_boss/general_boss_variable 的 boss 代号")

        if item["field"]:
            field = item["field"]
            item["bosses"] = f2b.get(field, [])
            item["thumb"] = thumbs.get(field) or (evidence.get(field) or {}).get("thumbnail")
            item["thumbnail_evidence"] = evidence.get(field)
            want = R.LEVEL_RAMP[0] if rnd / ROUNDS <= 1 / 3 else (
                R.LEVEL_RAMP[1] if rnd / ROUNDS <= 2 / 3 else R.LEVEL_RAMP[2])
            level = R.resolve_level(item["bosses"], want, sb, gv, gb)
            item["level_verified"] = level is not None
            if level is None:
                # 该 boss 在 boss_level_ok 里没有任何可行档位(gv 只有 100 档的变体),
                # 退到官方源关卡等级 / 目标档位,并把事实写清楚,不假装可解析。
                level = (evidence.get(field) or {}).get("source_level") or want
                detail.setdefault("level_note",
                                  "resolve_level 无可行档:boss 等级表缺档,level 取官方源关卡等级/目标档"
                                  ",落表前需按 wf_rogue_build 的 validate_built_rows 复核")
            item["level"] = _lvl(level)
            if host:
                detail.setdefault("host_quest", {k: host.get(k) for k in
                                                 ("cat", "logical", "path", "quest_id",
                                                  "name", "field")})
            if hosts.get(field):
                detail.setdefault("official_hosts", [
                    {"category": h["cat"], "orderedmap": h["logical"], "path": h["path"],
                     "quest_id": h["quest_id"], "name": h["name"], "level": h["level"]}
                    for h in sorted(hosts[field], key=_rank)[:4]])
            if not item["thumb"]:
                reason = (reason + "；" if reason else "") + "master 里没有这张 field 的官方缩略图"
        if detail:
            item["resolution_detail"] = detail
        if reason:
            item["unresolved_reason"] = reason
            failures.append(item)
        plan.append(item)

        mark = "OK " if item["field"] else "FAIL"
        print(f"[{rnd:02d}] {mark} {item['resolution'] or '-':10s} "
              f"{item['field'] or 'None':38s} lv={item['level']} "
              f"bosses={','.join(item['bosses']) or '-'} "
              f"| {label} <= {ref}")

    print()
    ok = sum(1 for it in plan if it["field"])
    print(f"[result] 解析成功 {ok}/{len(plan)} 层,失败 {len(plan) - ok} 层")
    for it in failures:
        print(f"    [FAIL] 第{it['round']}层 {it['boss_ref']!r}: "
              f"{it.get('unresolved_reason')}")

    if emit:
        out_path = pathlib.Path(out_dir)
        if not out_path.is_absolute():
            out_path = REPO_ROOT / out_path
        out_path.mkdir(parents=True, exist_ok=True)
        plan_path = out_path / "floor-plan.json"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
        print(f"[emit] {plan_path}")
    else:
        print("[check] 未落盘(--check);加 --emit 生成 floor-plan.json")

    return 0 if ok == len(plan) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="深渊连战：重逢(700102) 30 层逐层关卡解析表(设计表 Boss ID → field)")
    parser.add_argument("--check", nargs="?", const=DEFAULT_DESIGN, metavar="TABLE",
                        help="只解析并打印,不落盘(可指定设计表)")
    parser.add_argument("--emit", nargs="?", const=DEFAULT_DESIGN, metavar="TABLE",
                        help="解析并写出 floor-plan.json(可指定设计表)")
    parser.add_argument("--design", default=None, help="设计表路径")
    parser.add_argument("--leaders", default=DEFAULT_LEADERS, help="锁队长配置(取 character_id)")
    parser.add_argument("--out", default=DEFAULT_OUT, help="输出目录")
    parser.add_argument("--store", default="", help="WF_TARGET_STORE(master 视图根)")
    args = parser.parse_args(argv)

    design = args.design or args.emit or args.check
    if not design:
        parser.print_help()
        return 2
    return build_plan(store=args.store, design=design, leaders=args.leaders,
                      out_dir=args.out, emit=bool(args.emit))


if __name__ == "__main__":
    sys.exit(main())
