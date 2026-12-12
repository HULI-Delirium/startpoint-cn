#!/usr/bin/env python3
"""计算 700102（重逢塔）的 quest_time_revisions 指纹。

    python -B tools/compute-reunion-revision.py            # 算 700102，并顺带自检 700099/700100
    python -B tools/compute-reunion-revision.py --emit     # 打印可直接粘进 manifest 的条目片段

指纹口径与 `wf_quest_time_revision.py` 一致：取 `rush_event_quest.orderedmap` 里该事件的
有限楼层（1..last_floor），按 key 排序、紧凑 JSON、sha256。区别只是多了 700102。

为什么要单独算：700102 的楼层行**只存在于客户端补丁**里（服务端用自己的
`assets/abyss-reunion/abyss_reunion_quests.json`），官方脚本只认 700099/700100 两个事件，
所以发塔时这个指纹没有自动生成的地方，手填又会被
`getAbyssTowerResetRevision` 的一致性校验拒绝（marker 与 timing 必须同值且必须是 64 位 hex，
否则启动后第一次读到深渊塔就抛 `Invalid tower reset marker`）。

自检分两层：
1. 补丁里的 700099/700100 楼层必须与 master store（`--store`，默认 `D:/dsh-work/store-131`）
   的对应楼层**逐字节一致**——证明这个补丁没有夹带对一/二期塔的修改。
2. 700100 的重算值应当等于现网清单已声明的 `quest_time_revisions`（它自上次声明后没动过），
   这验证了哈希口径；700099 目前**对不上**，因为它在最后一次声明之后被改过（见 §11.5 的
   `before_sha256 9e23f48e…` 漂移记录），那是既存漂移，不是本工具的错。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOLS = REPO / "tools/fantasy-gauntlet-mod-tools"
sys.path.insert(0, str(TOOLS))

import wf_quest_lib as q  # noqa: E402

RUSH_QUEST_LOGICAL = "master/quest/event/rush_event_quest.orderedmap"
_digest = hashlib.sha1((RUSH_QUEST_LOGICAL + q.SALT).encode()).hexdigest()
RUSH_QUEST_MEMBER = f"production/upload/{_digest[:2]}/{_digest[2:]}"

FLOORS = {"700099": 98, "700100": 30, "700102": 30}


def revisions_from_table(table: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for event_id, last_floor in FLOORS.items():
        tower = table.get(event_id)
        if not isinstance(tower, dict):
            continue
        floors = {
            key: row for key, row in tower.items()
            if key.isdigit() and 1 <= int(key) <= last_floor
        }
        if not floors:
            continue
        canonical = json.dumps(floors, sort_keys=True, ensure_ascii=False,
                               separators=(",", ":")).encode("utf-8")
        out[f"rush:{event_id}"] = hashlib.sha256(canonical).hexdigest()
    return out


def declared_revisions(manifest_path: Path) -> dict[str, str]:
    """现网清单里最新一次声明（与 resolveAbyssTimeRevision 同口径：取最大 version）。"""
    if not manifest_path.is_file():
        return {}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    best: dict[str, tuple[str, str]] = {}
    for patch in manifest.get("patches", []):
        if not patch.get("enabled") or patch.get("type") != "patch":
            continue
        for key, value in (patch.get("quest_time_revisions") or {}).items():
            version = patch.get("version", "0.0.0")
            if key not in best:
                best[key] = (version, value)
                continue
            a = [int(x) for x in version.split(".")]
            b = [int(x) for x in best[key][0].split(".")]
            if a > b:
                best[key] = (version, value)
    return {key: value for key, (_, value) in best.items()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--patch", type=Path,
                        default=REPO / "out/abyss-reunion/patch-test/patch/pinball-1.4.356-1.4.358-1-reunion-tower.zip")
    parser.add_argument("--manifest", type=Path, default=REPO / "assets/asset-patch/manifest.json")
    parser.add_argument("--store", type=Path, default=Path("D:/dsh-work/store-131"),
                        help="master 生产视图根（里面有 production/upload）")
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("--json", action="store_true", help="机器可读输出（供 stage-reunion-deploy.py 调用）")
    args = parser.parse_args()

    if not args.patch.is_file():
        raise SystemExit(f"找不到补丁包：{args.patch}（先跑 wf_abyss_reunion_patch.py --emit）")

    with zipfile.ZipFile(args.patch) as zf:
        try:
            payload = zf.read(RUSH_QUEST_MEMBER)
        except KeyError:
            names = [n for n in zf.namelist() if not n.endswith("/")]
            raise SystemExit(f"补丁里没有 rush_event_quest 成员（有 {len(names)} 个成员时也找不到 {RUSH_QUEST_MEMBER}）")
    table = q.parse_node(payload)
    if not isinstance(table, dict):
        raise SystemExit("rush_event_quest 不是 OrderedMap")

    computed = revisions_from_table(table)
    declared = declared_revisions(args.manifest)
    checks: list[tuple[bool, str]] = []

    print(f"补丁：{args.patch.name}")

    # 第 1 层：确认补丁没有改动现有一/二期塔的楼层
    ok = True
    store_member = args.store / RUSH_QUEST_MEMBER
    if store_member.is_file():
        store_table = q.parse_node(store_member.read_bytes())
        for event_id, last_floor in (("700099", 98), ("700100", 30)):
            patched = {k: v for k, v in (table.get(event_id) or {}).items()
                       if k.isdigit() and 1 <= int(k) <= last_floor}
            base = {k: v for k, v in (store_table.get(event_id) or {}).items()
                    if k.isdigit() and 1 <= int(k) <= last_floor}
            touched = [k for k in sorted(set(patched) | set(base), key=int)
                       if patched.get(k) != base.get(k)]
            if touched:
                ok = False
                checks.append((False, f"{event_id} 夹带了改动"))
                print(f"[CHANGED] {event_id} 被本补丁改动了 {len(touched)} 层：{','.join(touched[:6])}…"
                      f"（不该发生，先查 wf_abyss_reunion_patch.py 的克隆逻辑）")
            else:
                print(f"[ok] {event_id} {len(patched)} 层与 master store 逐字段一致（本补丁没碰它）")
                checks.append((True, f"{event_id} 未改动"))
    else:
        print(f"[skip] 没有 master store（{store_member}），跳过「是否夹带改动」检查")

    # 第 2 层：口径自检（对得上说明哈希口径正确；700099 对不上是既存漂移）
    for event_id in ("700099", "700100"):
        key = f"rush:{event_id}"
        got, want = computed.get(key), declared.get(key)
        if got is None or want is None:
            continue
        if got == want:
            print(f"[ok] {key} 重算值等于现网声明（口径正确）")
        elif event_id == "700099":
            print(f"[note] {key} 重算 {got[:16]}… ≠ 现网 {want[:16]}…"
                  f"：该塔在最后一次声明之后被改过（既存漂移，见 handoff §11.5），与本补丁无关")
        else:
            ok = False
            print(f"[MISMATCH] {key} 重算 {got[:16]}… ≠ 现网 {want[:16]}…：口径不一致，别用下面的值")

    revision = computed.get("rush:700102")
    if revision is None:
        raise SystemExit("补丁里没有 700102 的有限楼层")
    if args.json:
        print(json.dumps({"revision": revision, "ok": ok,
                          "checks": [{"ok": c[0], "message": c[1]} for c in checks]}), file=sys.stdout)
    if not args.json:
        print(f"\n700102 指纹：{revision}")
    if args.emit and not args.json:
        entry = {
            "rush_tower_resets": {"rush:700102": revision},
            "quest_time_revisions": {"rush:700102": revision},
        }
        print("\n粘进 reunion 补丁的清单条目（两个字段必须同值）：")
        print(json.dumps(entry, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
