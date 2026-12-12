# 深渊连战：重逢 —— 交接文档

> 写于 2026-11-19，作者会话因 shell 执行器故障中断。接手的人（或新会话）从 §9 的第一步开始即可。
> 仓库：`D:\dsh-work\repos\startpoint-cn`（测试服 175 的代码仓）。
> 本文件不含任何已上线的改动：截至写作时，正式服仍是 **1.4.356 + 140 条边**。

## 0 一句话

二期深渊「深渊连战：重逢」（事件 700102，30 层，每层锁一个退休老角色当队长）的设计表已经填完，工具已能读；**还没生成任何数据、没写任何服务端代码**。

## 1 现状

| 项 | 状态 |
| --- | --- |
| 设计表 30 关 | 已填完（`docs/systems/abyss-reunion-design-table.xlsx`，sheet「关卡设计」） |
| 队长唯一性 / 属性与角色表一致 | 人工核对通过（30 个 ID 全存在、不重复） |
| 表 → 配置的生成器 | `tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion.py` 已有 `--check/--emit` |
| 生成器对这张表的兼容 | 已改（顿号、`\`），**但没跑过**，本会话 shell 坏了 |
| 服务端代码 | 未动 |
| 客户端入口 | 未定方案，未动 |
| 关卡资源（敌人/血量/属性耐性） | 未生成 |

## 2 设计决定（已定 / 待定）

**已定（用户 11-19 拍板）：**

1. 血量就按表里的值走（30→1000 亿，非线性），测试服实测后再调。不要按一期 20→100 亿压。
2. 封锁列写 `\` 的三层（16、17、30）就是**不封锁**，不是漏填。
3. Boss ID 三种写法由实现方统一：**以数字关卡 ID 为准**，场景 key 当别名保留；`"1 / 9"`、`"boss_battle_quest:1020001 …"` 只是人手填的参考。

**待定：**

- 客户端入口走哪条路（见 §6）：新发一次资源包做第三入口，还是把重逢做成 700099 的第三档 folder。
- 这 30 层要不要带「进阶 EX」（用户 11-15 说过 EX 后面再做，编号预留 700103）。

## 3 30 关设计表（原样转录，便于新会话起步）

| 层 | 关卡ID | 锁定队长 | 角色ID | 属性 | Boss | Boss ID（原样） | 血量(亿) | 本关封锁 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 700102001 | 觅星少年·阿尔克 | 1 | 火 | 小怪群 | main_10_11_4 | 30 | 光、暗、风、水、雷 |
| 2 | 700102002 | 勇气的守护者·莱特 | 131182 | 雷 | 主线boss·魔王 | main_7_14_2 | 100 | 光、暗、火、水、风 |
| 3 | 700102003 | 白虎兽人·白 | 10 | 风 | 白虎 | 1 / 9 | 30 | 光、暗、火、水、雷 |
| 4 | 700102004 | 损坏的女神·史黛拉 | 253013 | 光 | 另一个史黛拉 | stella_copy_boss_single | 30 | 水、火、风、雷 |
| 5 | 700102005 | 森林爱子·茶露亚 | 341002 | 风 | 不死王 | 1 / 1 | 20 | 光、暗、火、水、雷 |
| 6 | 700102006 | 温柔的不死王·瑞西塔尔 | 341003 | 风 | 雷霆树妖 | 1002004 | 20 | 光、暗、火、水、雷 |
| 7 | 700102007 | 觉醒的古代兵器·奈芙提姆 | 151001 | 光 | 废墟魔像 | 1006004 | 40 | 暗、火、水、风、雷 |
| 8 | 700102008 | 横渡星海的海盗船长·玛丽娜 | 111002 | 火 | 海盗船长火焰等 | pirates_enemy_captain | 40 | 光、暗、风、水、雷 |
| 9 | 700102009 | 深海人鱼公主·亚美莉亚 | 221003 | 水 | 人鱼老人 | mermaid_oldman | 30 | 光、暗、风、火、雷 |
| 10 | 700102010 | 理智黑豹·黑 | 331004 | 雷 | 克劳斯 | wolf_assassin | 20 | 光、暗、火、水、风 |
| 11 | 700102011 | 獠牙贵公子·阿尔伯特 | 331005 | 雷 | 红枪一等兵等 | dog_tribe_soldier | 20 | 光、暗、火、水、风 |
| 12 | 700102012 | 机人歌姬·蒂亚 | 251001 | 光 | 统括AI | 100421003 | 25 | 暗、火、水、风、雷 |
| 13 | 700102013 | 机人绅士·雷吉斯 | 231003 | 雷 | 指挥者 | 100100002 | 30 | 光、暗、火、水、风 |
| 14 | 700102014 | 断云武士·宗士郎 | 241003 | 风 | 五行·稻穗 | boss_fox_oracle | 40 | 光、暗、火、水、雷 |
| 15 | 700102015 | 稀世阴阳师·水善 | 121002 | 水 | 八岐大蛇 | boss_battle_quest:1020001 八岐大蛇 | 50 | 光、暗、风、火、雷 |
| 16 | 700102016 | 老练的猎人·威隆 | 161002 | 暗 | 歼灭者 | epuration_boss_another_single | 100 | `\`（不封锁） |
| 17 | 700102017 | 自由子弹·贝瑞塔 | 151006 | 光 | 女王拉芙 | 100401004 | 100 | `\`（不封锁） |
| 18 | 700102018 | †暗黑少女†·蒂妮 | 161021 | 暗 | 诅咒伊尔比斯 | devil_commander_evil | 80 | 光、火、水、风、雷 |
| 19 | 700102019 | 希望之子·艾丝缇莉艾尔 | 141015 | 风 | 魔族男性 | devil_leader | 80 | 光、暗、火、水、雷 |
| 20 | 700102020 | 白花机人·雷吉斯 | 131020 | 雷 | 背鳍三兄弟 | 1023004 | 100 | 光、暗、火、水、风 |
| 21 | 700102021 | 星花忍者·花火 | 111015 | 火 | 青之女王 | 1035004 | 100 | 光、暗、风、水、雷 |
| 22 | 700102022 | 旅行中的空腹剑士·佩可莉姆 | 151011 | 光 | 暗凤 | 1056005 | 100 | 暗、火、水、风、雷 |
| 23 | 700102023 | 开启门扉之人·珂艾特 | 161039 | 暗 | 光蜘蛛杜姆欧 | 1055005 | 400 | 光、火、水、风、雷 |
| 24 | 700102024 | 全能奉献女仆妹妹·雷姆 | 121027 | 水 | 猩红巨熊 | 1024004 | 400 | 光、暗、火、风、雷 |
| 25 | 700102025 | 天穹骑士·泽赫尔 | 151069 | 光 | 歼灭者 | high_epuration_boss_single | 400 | 暗、火、水、风、雷 |
| 26 | 700102026 | 结界能力者·见岛勇希 | 121070 | 水 | 形似弁天的魔物 | benzaiten | 400 | 光、暗、火、风、雷 |
| 27 | 700102027 | 重力能力者·伊野里翔太 | 161082 | 暗 | 影丘龙一 | psychic_projection | 400 | 光、火、水、风、雷 |
| 28 | 700102028 | 拥抱梦想的旅人·蕾薇 | 161201 | 暗 | 吞噬星辰之物 | epuration_boss_dragon_main | 800 | 光、火、水、风、雷 |
| 29 | 700102029 | 踏上同样旅途之人·诺瓦 | 151182 | 光 | 异形歼灭者 | epuration_boss_variant_ver_single | 800 | 暗、火、水、风、雷 |
| 30 | 700102030 | 双星之剑·阿尔克 | 151165 | 光 | 始龙之眼 | eye_dragon_boss_ch12 | 1000 | `\`（不封锁） |

Boss 数字 ID 对照（用 `docs/systems/boss-id-reference.xlsx` 查全量）：

- `1002004` 雷霆树妖、`1006004` 废墟魔像、`100421003` 统括AI、`100100002` 指挥者、`100401004` 女王拉芙、`1023004` 背鳍三兄弟、`1035004` 青之女王、`1056005` 暗凤、`1055005` 光蜘蛛杜姆欧、`1024004` 猩红巨熊、`1020001` 八岐大蛇。
- 场景 key（`main_10_11_4`、`main_7_14_2`、`stella_copy_boss_single`、`pirates_enemy_captain`、`mermaid_oldman`、`wolf_assassin`、`dog_tribe_soldier`、`boss_fox_oracle`、`epuration_boss_another_single`、`devil_commander_evil`、`devil_leader`、`high_epuration_boss_single`、`benzaiten`、`psychic_projection`、`epuration_boss_dragon_main`、`epuration_boss_variant_ver_single`、`eye_dragon_boss_ch12`）对应 `assets/asset-patch/audit/abyss-swap-thunder-pf-1.4.108-test/floor-details.json` 里的 `pick.field`；数字 ID 可以从 `docs/quest_drop_table.json` 的 `main/ex` 分类按缩略图路径反查（`build_boss_ids.py` 做过，266 条映射）。
- `"1 / 9"`、`"1 / 1"` 是幻想连战 `mode15_abyss_plan.json` 的「来源关卡 / 阶段」参考，不是可直接使用的 ID。

## 4 编号规则

- 事件 ID：`700102`（700099 普通深渊、700100 深渊 EX、700101 商店 ID 已占用）。
- 关卡 ID：`event_id * 1000 + 层号` → `700102001..700102030`。
- folder：`1`（有限塔，与 700099 一致）。
- 未来 EX：`700103`，解锁门槛照 700100（通关 700102 真实记录）。

## 5 服务端接线清单（改动点，行号会漂，按符号找）

### 5.1 锁队长（核心，1 处校验）

- 开战入口：`src/routes/api/rushEvent.ts` 的 `POST /event/rush/battle/start`（不是 `/event/rush/start`）。
- 现在顺序：`isContentQuestOpenAt` → rank 门禁 / `canStartAbyssQuestSync`（失败回 `result_code: 4050`）→ 事务内 `captureBattleRosterSync({playerId, questCategory: RUSH_EVENT, questId, partyId, fixedParty})`（大约 `:837`）→ `startLeaderboardQuestSync` → `insertActiveQuest`。
- **队长校验必须放在 `captureBattleRosterSync` 之后的同一事务里**，前置门禁那时还没读队伍。
- 比对字段：`battleRoster.party.characters[0]`（`players_parties.character_id_1`）与 `abyss_reunion_leaders.json` 的 `leaders[round].character_id`；`slot` 固定 0。
- 失败返回原生 `result_code: 4050`，客户端显示 `quest_start_out_of_period_error`（文案在 `master/string/ui_string.orderedmap`，全服共用一条，见 §8 风险 1）。
- 结算侧：`src/routes/api/singleBattleQuest.ts` 结算时用 `pending.battleRoster`（开战快照）而不是重新取队伍；不要绕过。

### 5.2 队伍名单的空洞（必须堵）

`src/lib/quest/battle-roster.ts` 的 `captureBattleRosterSync`：

- `fixedParty` 有值 → `{party: null, fixedParty}`；
- `partyId` 是 `[1000,2000,3000,4000,9001,10000]` 这类客户端自带的推荐/固定/历史/临时来源 → `{party: null}`；
- 其余才按 `partyCategoryForRushEvent(questId/1000)` 查 `players_parties`。

→ 重逢的锁队长校验里，`party === null` 必须 **fail closed**（拒绝或重新读库），否则玩家用这些 partyId 直接绕过。

### 5.3 事件注册

- `src/lib/abyss-modes.ts`：`ABYSS_NORMAL_EVENT_ID=700099`、`ABYSS_EX_EVENT_ID=700100`、`ABYSS_EVENT_IDS=[700099,700100]`、`ABYSS_FINITE_ROUNDS=30`；`abyssEventFromQuest` 只认这两个事件。若走「新事件」方案，把 700102 加进来；若走「700099 第三档 folder」方案，不要加。
- `src/lib/rush-party-categories.ts:11` `partyCategoryForRushEvent`：700099→`ABYSS_NORMAL`、700100→`ABYSS_EX`、700098→`FANTASY`、其余→`RUSH`。重逢要有独立编队分类，就得在这里加映射（并确认客户端 `PartyCategory` 枚举、独立编队 helper、`ensureSpecialEventPartyGroupsSync` 都认）。
- `assets/rogue_event.json`：加 `700102` 事件条目（含 `per_round_drops`）。
- `assets/rush_event_quest.json`：30 条精简任务（`name`、`bRankTime/aRankTime/sRankTime/sPlusRankTime`、`rankPointReward`、`characterExpReward`、`manaReward`、`poolExpReward`、`rushEventId`、`rushEventFolderId`、`rushEventRound`），键 `700102001..030`。
- `assets/rush_event_quest_folder.json`：`700102` → folder `1` → 30 档奖励数组。

### 5.4 进度 / 计时 / 排行榜隔离

- `src/data/domains/abyss-tower-progress.ts:7`：`getAbyssTowerResetRevision(eventId)` 要求 manifest 里有 `rush_tower_resets["rush:700102"]`（64 位 hex）且与同一 patch 的 `quest_time_revisions` 一致，否则抛 `Tower ... changed without a matching progress reset marker`。
- `canStartAbyssQuestSync`：EX 走 `hasAbyssExUnlockSync`；普通塔 round 必须等于「已通关数 + 1」；`round 99` 是原生无尽兼容。
- 换塔/改塔内容 → 全塔最佳用时清空（见 `docs/systems/abyss-best-times.md`）。

### 5.5 属性封锁与副标题

- 封锁的实现在生成器侧：`tools/fantasy-gauntlet-mod-tools/wf_rogue_build.py` 的 `guarantee_element_bans`（每关 2~5 个、`r>=99` 记封锁）+ `wf_rogue_element_channel.py` 写进副标题。
- 客户端展示走 `sub_name` 的「【关卡资料：{json}】」通道（`tools/fantasy-gauntlet-mod-tools/wf_abyss_quest_details.py`），现有客户端可直接读；更细的「关卡详情」弹窗是另一个补丁（`client-patch/abyss-detail-ui/`，只覆盖 700099）。
- 生成 30 关楼层的入口：`wf_rogue_build.py` 的 `build_deep_abyss_folder_leaf`（约 `:7482`）。

### 5.6 装备门禁（容易漏）

- 深渊装备 `8000101..8000115` 在客户端有白名单，iOS 补丁写死 `group0/inner17 quest_id/1000 == 700099`；**新事件 700102 不在白名单里**，玩家在重逢里会用不了深渊装备。要走新事件方案，这条客户端补丁必须一起扩。
- 幻想连战专属装备/魂珠 `100013..100023` 由服务端 6 个入口统一拦（返回 4050），重逢必须继续拦——别把它放进幻想连战关卡号段。

## 6 客户端入口的三条路

1. **新资源包（与 EX 同款）**：活动页加第三个并列入口。入口条目在客户端资源包表里，服务端只做兜底（`/summary` 里那段注释写明了）。工作量和 EX 一样：改资源包 + 一次 APK 补丁？
2. **700099 第三档 folder**：`assets/rush_event_quest_folder.json` 支持 event → folder 1..4；客户端深渊页有难度/文件夹选择（`repairDeepAbyssEndlessFolderLockSync` 的注释里提到「challenging another difficulty」）。好处是装备白名单、编队分类、详情范围全部继承 700099；代价是标签文字由客户端决定，且要先确认 folder 列表是不是数据驱动的。
3. **复用 700100 EX 的入口位**：不推荐，EX 的解锁/排行逻辑会混进来。

## 7 工具与环境

### 7.1 生成器

```bash
cd D:/dsh-work/repos/startpoint-cn
python -B tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion.py \
  --check docs/systems/abyss-reunion-design-table.xlsx
python -B tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion.py \
  --emit docs/systems/abyss-reunion-design-table.xlsx --out out/abyss-reunion
```

- 校验规则：30 层齐全、队长 ID 唯一、属性合法且不落在本关封锁、封锁 ≤5（0 个只告警）、第 2~30 关必须有 Boss 与正血量、血量偏离基准仅告警。
- `--emit` 产出 `abyss_reunion_leaders.json`（`leaders[round] = {quest_id, character_id, name, element, slot: 0, banned_elements, boss, hp_yi}`）与 `abyss_reunion_subtitles.json`。

### 7.2 交接前做过的未验证改动

`tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion.py`：

- `split_bans` 现在把 `，`、`、`、`;`、`；`、`|` 都当分隔符，`\`、`/`、`无`、`-`、`—` 视为空 → 顿号串和 `\` 不再报错。
- `validate` 里封锁数量改为：`>5` 报错、`==1` 报错、`==0` 只告警。

**这两处没跑过**（写交接时 shell 不可用），第一步请先 `--check` 验证。

### 7.3 环境

- 本会话的 shell 不可用：`EXECUTOR_UNAVAILABLE: Niubash payload is unusable … move DSH_HOME outside the workspace`。原因是会话工作区就是 `C:\Users\BULI\.dsh`（= DSH_HOME）。**新会话把工作目录设成 `D:\dsh-work\repos\startpoint-cn` 即可**（先 `echo ok` 验证）。
- mod-tools 视图要用 `D:\dsh-work\store-131\production\upload`（1.4.131 基线，重建过）+ 链上 zip；`profiles/local.json` 的 `paths.store` / `paths.store131` 已指向它。
- 测试服实例：`C:\startpoint-cn-test`，HTTP **18001**、会话 TCP **18003**，`CDN_BASE_URL` 仍指 R2，测试边走 `LOCAL_PATCH_FILES` 白名单。
- 测试客户端：`D:\dsh-work\apk\安卓1101-测试服-v1.apk`（sha256 `b1a15f70e5155633443c288c63ce41c29e87b9a6d81cb1b876037ee57077f9ee`）。

## 8 已知风险

1. **4050 文案只有一条**：`quest_start_out_of_period_error` 全服共用，锁队长失败时玩家看到的是「检查关卡开放状态、入场门票和队伍限制」，不会说「本关需要 XX 当队长」。缓解靠列表/编队页的副标题「本关队长：XXX（主位 1）」。
2. **`party === null` 的绕过**（§5.2），必须 fail closed。
3. **装备白名单**（§5.6）会让玩家在重逢里无法使用深渊装备。
4. **血量曲线与一期差距大**：用户明确要求按表走，测试后调；生成资源时不要按 20→100 覆盖。
5. **进度重置标记**：新塔必须登记 `rush_tower_resets` 与 `quest_time_revisions`，否则 `canStartAbyssQuestSync` 抛错或放行旧进度。
6. **入口在客户端**：不做资源包就只能走 folder 方案，别指望服务端加个事件 ID 玩家就能看到。

## 9 下一步（按顺序）

1. `--check` 跑一遍设计表，处理剩余报错/告警（预期：血量告警 20+ 条、三层无封锁告警 3 条）。
2. `--emit` 生成 `out/abyss-reunion/abyss_reunion_leaders.json` + 副标题，人工抽查 3 层。
3. 生成 30 关楼层资源（复用 `wf_rogue_build.py` 的 `build_deep_abyss_folder_leaf`），确认封锁与血量进表。
4. 服务端：事件注册（§5.3）→ 队长校验（§5.1，含 §5.2 的 fail closed）→ 进度/排行隔离（§5.4）。
5. 起测试服（18001）用测试包验证：登录 → 进塔 → 第 1 关带错队长应被 4050 → 带对队长可开 → 通过后第 2 关解锁。
6. 再决定客户端入口（§6），最后才碰正式服。

## 10 相关文件

- 设计表：`docs/systems/abyss-reunion-design-table.xlsx`
- 设计说明：`docs/systems/abyss-reunion-design.md`
- Boss 名单/ID：`docs/systems/boss-id-reference.xlsx`、`docs/systems/abyss-boss-roster.xlsx`
- 一期/EX 参考：`docs/systems/abyss-normal-ex-design.md`
- 属性封锁：`docs/systems/abyss-element-ban.md`
- 最佳用时/重置：`docs/systems/abyss-best-times.md`
- 生成器：`tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion.py`
- 参考实现：`tools/fantasy-gauntlet-mod-tools/wf_rogue_build.py`、`wf_abyss_quest_details.py`
- 客户端入口先例：`client-patch/abyss-ex/README.md`、`client-patch/abyss-detail-ui/README.md`
- 测试服搭建：`docs/server-ops/新测试服搭建与运维.md`
- 正式服现状与事故：`docs/server-ops/StarPoint-CN-正式服现状与发布事故-20261115.md`

## 11 进度（2026-11-19 更新）

> 执行层交接（文件地图、铺包步骤、环境坑）另见 [`abyss-reunion-session-handoff-20261121.md`](abyss-reunion-session-handoff-20261121.md)。

入口方案已定：**新事件 700102**（不是复用 700099 的第三档 folder）。理由见 §6；关键在于 questId 前缀决定事件归属，复用会让进度/重置/回合上限全部要改建制内既有假设。

| 步骤 | 状态 | 产物 |
| --- | --- | --- |
| §9-1 `--check` | ✅ | 30 层通过，26 条告警全部预期（22 条血量偏离一期、第 1 层热身心跳、16/17/30 无封锁） |
| §9-2 `--emit` | ✅ | `out/abyss-reunion/abyss_reunion_leaders.json`、`abyss_reunion_subtitles.json`、`verify_emit.py`（30 层逐字段回归 0 差异） |
| §9-3 楼层资源（服务端三表） | ✅ | `assets/rush_event_quest_folder.json`、`assets/rogue_event.json` |
| §9-3 楼层资源（客户端补丁） | ✅ | `out/abyss-reunion/patch/pinball-1.4.357-1.4.358-1-reunion-tower.zip`（16 成员 / 4,116,718 B / sha256 `3f94d7f0…`）+ `wf_abyss_reunion_patch.py`、`verify_patch_output.py`、`floor-details.json`、`manifest-fragment.json` |
| §9-4 服务端接线 | ✅ | 见下 |
| §9-5 测试服实测 | ⬜ | 本机没有 `C:\startpoint-cn-test`、没有 `.env`、package.json 无 deploy 脚本 → 必须由部署方在测试服执行，步骤见 §12；铺包与自检已脚本化（§11.4） |

### 11.1 服务端接线（已完成）

- `src/lib/abyss-modes.ts`：`ABYSS_REUNION_EVENT_ID = 700102` 进 `ABYSS_EVENT_IDS`；`abyssFiniteRounds(eventId)`（700099 是 98 层，其余 30）；`isAbyssReunionEvent` / `isAbyssReunionQuest`。
- `src/lib/abyss-time-revision.ts`、`src/data/domains/abyss-time-revision.ts`：回合上界改问 `abyssFiniteRounds`，否则 700102 的楼层会被判成「非有限层」。
- `src/lib/abyss-reunion-leaders.ts`：队长表加载 + `assertAbyssReunionLeader(questId, roster)`。`roster.party === null` 视为不匹配（§5.2 的 fail closed 落在这里）。
- `src/routes/api/rushEvent.ts`：`battle/start` 事务内、`startLeaderboardQuestSync` 之前做队长校验；失败回 4050（msgpack）且不落任何状态。
- `src/routes/api/rushEvent.ts` 内容闸门豁免：`rushEventEntryOpen(eventId)`、`requireRushClaim` 提前返回、两处 `isContentQuestOpenAt` 短路。**原因见 §11.2**。
- 任务行：`assets/abyss-reunion/abyss_reunion_quests.json` + `src/lib/abyss-reunion-quests.ts`（`rushQuestSync` 统一入口），四个路由改用它：`rushEvent.ts`、`singleBattleQuest.ts`（开始/结算）、`questUnlock.ts`。
- 工具：`tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_assets.py`（`--check`/`--emit`，幂等，含「受审表被污染」守卫）、`wf_abyss_reunion_floors.py`（30 层 Boss→field 解析）。
- 测试：`tests/abyss-reunion-tower.test.cjs` 11/11（另有 `abyss-reunion-revision` 6/6、`abyss-reunion-inspect` 3/3）（塔配置完整性、入口可进、错队长 4050、`party_id=1000` fail closed、正队长可开可结算、跳层被拒、下层解锁）。tsc 通过（必须 `NODE_OPTIONS=--max-old-space-size=8192 npx tsc`，默认 2GB 堆会 OOM）。

### 11.2 踩坑：受审内容目录是 sha256 死锁的

`assets/rush_event_quest.json` 被 `assets/content_catalog.json` 的 `serverResources[].sha256` 锁住，而 `src/lib/content-operations.ts:64-65 reviewedExistingLoaderRebind` 又把 **`src/lib/assets.ts` 自身的哈希**写死（`62261d5109f8…`）。因此：

- 往受审任务表加 30 行 → 所有 `rush_event` 内容定义失配 → 内容决策 409「客户端与服务端定义缺失、冲突或目录已过时」。
- 改 `src/lib/assets.ts`（哪怕加 4 行 re-export）→ loader 哈希不匹配 → 同样的 409。

两者都会让**现网 700099/700100 崩**，`tests/rush-battle-roster.test.cjs` 22 例全红就是这两条的直接证据。所以重逢塔的任务行放在服务端自有表 `assets/abyss-reunion/abyss_reunion_quests.json`，由 `rushQuestSync` 在运行时注入；`assets/rush_event_quest.json` 与 `src/lib/assets.ts` 保持 HEAD 原样（`wf_abyss_reunion_assets.py --check` 会守住这一点）。

`assets/rogue_event.json`、`assets/rush_event_quest_folder.json` **不在** sha256 名单里，可以正常追加。

### 11.3 客户端补丁（已生成，未发布）

`pinball-1.4.357-1.4.358-1-reunion-tower.zip`，16 个成员：`rush_event` / `rush_event_quest_folder` / `rush_event_quest`（30 行 ×103 列）、`field_data` / `zone`（每层私有 `mod_reunion_fN` / `mod_reunion_zN`，精确替换 Boss 代号）、`general_boss` / `boss_level` / `general_boss_variable` / `general_boss_state`、`standard_boss` + 3 份 ESDL（22/23/28 层血量在 `au[*].d.T1`，不在表里）、以及 13/15/17 层的 `conductor` / `orochi` / `touyakiren_ceo` 家族。血量全部绝对落表并回读校验（30 层相对误差 ≤1e-6）。

版本号：**1.4.358 / depends_on 1.4.357**——1.4.357 已被另一条候选（`gerald-moon-nerf-1.4.357`）占用。`cdn_version` 目前是 1.4.356，候选期**不要动**（1.4.357 候选也没动）。

独立复核脚本 `out/abyss-reunion/verify_patch_output.py` 五项断言全绿：成员 sha256 与 zip 一致、30 层逐字段回读、场地不得落在 `mod_abyss_ex_*` / `mod_rogue_*` 前缀、战斗表克隆完整、血量回读等于 `hp_yi`。首版曾因「只在有 Boss 时写 c98 场地」让第 1 层继承模板的 `mod_abyss_ex_f1`（会去打 EX 塔的场地），已修。

### 11.4 部署工具（2026-11-19 新增）

这次改动跨四类落点（8 个 `.ts`、自有两张表、两张共享表里的追加项、客户端补丁 zip + 清单条目），漏一处启动都不报错，只有玩家点到那一层才炸。所以铺包与自检都脚本化了：

- `tools/stage-reunion-deploy.py --target <部署根>`：默认**演练**，加 `--apply` 才写盘。整文件覆盖 8 个源文件与自有资源表；对 `assets/rogue_event.json`、`assets/rush_event_quest_folder.json` 只**追加** `700102` 条目（别的会话也在改这两张表，不能整文件覆盖）；装 zip 到 `assets/asset-patch/active/` 并合并清单条目（`depends_on` 取 `--base-version`，默认 1.4.356）、把 `cdn_version` 推到 1.4.358。`--no-patch` 只铺服务端，`--reset-marks` 顺带补重置标记（指纹由 `tools/compute_reunion_revision.py` 现算，见 §11.5）。
- `tools/verify-reunion-deployment.cjs --root <部署根>`：不连库不连网，查队长表 30 层唯一、自有任务表 30 行、受审表没被写进 700102、folder/rogue 条目、`out/` 构建是否比源码新、清单条目与 `active/` 里的 zip、**补丁下发地址**（见下）、重置标记。FAIL 退出码 1，`[todo]` 只是提醒未完成项。
- 负向测试 `out/abyss-reunion/negtest_verify_deploy.py`：故意制造 7 种破坏（队长重复、受审表被污染、rogue rounds 错、缺层、folder 缺失、队长表丢文件、清单有条目但 active/ 缺 zip）确认自检全部报 FAIL，装好后全绿。

**补丁下发地址是新的必查项**：`buildDiffList`（`src/routes/cn/asset.ts:375-420`）只在命中 `LOCAL_PATCH_FILES` 文件名白名单、或 `key.to > LOCAL_PATCH_AFTER` 时才把 URL 前缀换成 `LOCAL_PATCH_BASE_URL`，否则按 `CDN_BASE_URL`（R2 桶）拼。R2 上没有我们这条边 → 客户端 404 → **弹「发生了意想不到的错误」并挡在登录**（2026-11-15 全服事故）。所以 `.env` 必须有：

```
LOCAL_PATCH_BASE_URL="http://<测试服IP>:18001/patch/cn"
LOCAL_PATCH_FILES="pinball-1.4.356-1.4.358-1-reunion-tower.zip"
# 或：LOCAL_PATCH_AFTER="1.4.356"
```

测试服要用**单跳包** `pinball-1.4.356-1.4.358-1-reunion-tower.zip`（`--base-version 1.4.356` 生成，内容与 1.4.357 起点的包**逐字节相同**——差分永远是「当前 master store（1.4.356）→ 本补丁」，文件名里的 base 只是标签）。测试客户端是 1.4.356，给 1.4.357 起点的包会让它先缺一跳。

### 11.5 时间指纹（quest_time_revisions）

`getAbyssTowerResetRevision` 对 `rush_tower_resets[key]` 与 `quest_time_revisions[key]` 做严格校验：两者都必须是 64 位小写 hex 且**同值**，否则第一次读到该塔就抛 `Invalid tower reset marker` / `Tower rush:700102 changed without a matching progress reset marker`——不是警告，是异常。所以这两个字段不能手填，也不能填占位。

`tools/compute_reunion_revision.py` 现算：从补丁 zip 里取出 `rush_event_quest.orderedmap`（成员路径就是 `sha1(logical + SALT)`，与 `wf_quest_time_revision.py` 同一个口径），取该事件 1..30 层，按 key 排序、紧凑 JSON、sha256。

- **700102 当前指纹：`7376b388211bbc0d5ccd1a832864cd950210765e8018b6cfacd8ff357a72b1f8`**（补丁不变则不变；重出包后重算）。
- 自检 1：同一份补丁里 700099/700100 的 30 层与 master store 逐字段一致 → 证明补丁没夹带对一/二期塔的修改。
- 自检 2：700100 的重算值 `cd773d63…` 等于现网清单已声明值 → 哈希口径正确。
- 700099 重算 `9f82a962…` ≠ 现网 `67d91dec…`：**既存漂移**，与本次改动无关（§11.5 上面那条 `before_sha256 9e23f48e…` 漂移记录指向同一件事）。发布前重捕 `content_resource_source` 时要一并查清。

### 11.6 仍未做



- `assets/asset-patch/manifest.json` 的 `rush_tower_resets["rush:700102"]` 与同值 `quest_time_revisions["rush:700102"]`：正式发布前必须补（值已能现算，见 §11.5；`stage-reunion-deploy.py --reset-marks` 会写入）。当前不补的后果是「不重置」（新塔无历史进度，无害）且顺序校验仍生效（对无标记的塔走连续计数），但 `src/routes/cn/abyssRecords.ts` 的逐层纪录入口要求 revision 非空，届时会拿不到 revision。
- 第 4/6/24 层 boss 等级：Boss 等级表没有可行档，已用官方源关卡等级并标 `level_verified:false`，落表前需人工复核。
- 客户端入口可见性、深渊装备 8000101..8000115 门控、逐层纪录入口：属安装包层（§6），资源包改不到。
- **发布前必须重捕 `assets/content_resource_source.json`**（`node tools/capture-content-resource-source.cjs`）：本补丁改了 `master/quest/event/rush_event.orderedmap` 与 `rush_event_quest.orderedmap`，两者都在该文件的 `resources` 里，不重捕则内容运营/抽卡修订一侧报「Content business definitions changed; review required」。注意 `rush_event_quest.orderedmap` 的 `before_sha256`（`9e23f48e…`）当前已不等于记录值（`f6e8323b…`），说明现状已漂移，重捕前要先确认漂移来自哪次已发布改动。
- 敌血公式 `c2 × c3 × correction[level] × K[level]` 的 K 只逆向确认了 79/80/89/90/99/100 六档，而血量是按绝对目标反解的，因此 **c95 必须写反解档位**，不能写设计表的显示等级：第 4 层设计等级 68 → 落表 79（`level_substituted`）。曾一度写成 68，会让客户端用未知的 K[68] 去乘按 K[79] 解出的 c2，血量整体偏移且偏移量不可知。已修，并在 `wf_abyss_reunion_patch.py` 与 `verify_patch_output.py` 两处加了断言（c95 必须等于 solve_level 且落在已确认 K 档）。第 6/24 层等级 80 本身就是已确认档位（`level_verified:false` 只是 Boss 等级表缺行，取的是官方宿主关卡等级），HP 公式精确。
- 继承的未知语义格 c71/c72 沿用 700100 同轮次模板（第 2 层因此带 `c71=1, c72=0.2`），未归一化。

## 12 测试服（18001）验证步骤

**一条命令版**：铺完包后在部署根里跑

```bash
node tools/run-reunion-preflight.cjs                # tsc(8GB 堆) → 部署自检+真实代码校验 → 3 个用例
node tools/run-reunion-preflight.cjs --skip-build   # 已经编译过
node tools/run-reunion-preflight.cjs --root D:/startpoint-cn-test
```

它只回答「服务端侧是否就绪（go / no-go）」，客户端那部分仍要人肉看 §12.1。

前置：测试服按 `docs/server-ops/新测试服搭建与运维.md` 独立部署（`C:\startpoint-cn-test`，18001/18003，**独立** `.database` / `.cdn` / `asset-patch`，绝不与正式服共用）。

0. **铺包（一条命令，先演练再写）**：

   ```bash
   python -B tools/stage-reunion-deploy.py --target C:/startpoint-cn-test                          # 演练，列清单
   python -B tools/stage-reunion-deploy.py --target C:/startpoint-cn-test --apply --reset-marks     # 写盘（含时间指纹）
   ```

   **测试服在另一台机器上时**（本开发机没有 `C:\startpoint-cn-test`），先出一个便携包，再在那边执行：

   ```bash
   # 开发机
   python -B tools/stage-reunion-deploy.py --bundle out/abyss-reunion/reunion-deploy-bundle.zip
   # 测试服（解压到任意临时目录即可，脚本会从自己所在位置找源文件）
   python -B _reunion_stage/tools/stage-reunion-deploy.py --target C:/startpoint-cn-test --apply --reset-marks
   ```

   便携包 32 个文件 / 4.3 MB：12 个服务端文件 + 2 张共享表的 700102 片段 + 补丁 zip + 打包/指纹脚本（含 `wf_quest_lib` 的 import 闭包）。**指纹先算后写**：算不出来会整体中止，不会留下半装状态。

   然后 `.env` 加两行（**漏了就是 404 + 登录弹错**，见 §11.4）：

   ```
   LOCAL_PATCH_BASE_URL="http://<测试服IP>:18001/patch/cn"
   LOCAL_PATCH_FILES="pinball-1.4.356-1.4.358-1-reunion-tower.zip"
   ```

1. 在测试服目录里 `NODE_OPTIONS=--max-old-space-size=8192 npx tsc`，确认 `out/` 已更新；跑**自检闸门**

   ```bash
   node tools/verify-reunion-deployment.cjs --root .
   ```

   必须看到「自检通过」且没有 `[FAIL]`。下面这条自动化用例已经覆盖了 §12 步 5–8 的服务端判定（错队长 4050、`party_id` 空名单 fail closed、正队长可开可结算、跳层被拒、下一层开），所以手工验证的重点是**客户端**：入口是否可见、资源是否更到 1.4.358、逐层独立编队能不能用。

   ```bash
   node --test tests/abyss-reunion-tower.test.cjs
   ```装了指纹之后再加 `--runtime`：它会用编译产物里**真实的** `getAbyssTowerResetRevision(700102)` 跑一遍清单——格式/同值只要差一点，那函数抛的是异常，静态检查看不出来。

   ```bash
   node tools/verify-reunion-deployment.cjs --root . --runtime
   node --test tests/abyss-reunion-revision.test.cjs     # 指纹校验的六个分支（含"必须抛错"的两种）
   ````[todo]` 是「还没做但不会报错」的项（例如清单里还没有这条补丁），正式发布前要清零；用 `--reset-marks` 铺过之后连重置标记也不该再是 todo。
2. `python -B tools/fantasy-gauntlet-mod-tools/wf_abyss_reunion_assets.py --check` → 期望「700102 的 30 层已登记」；再跑 `--emit` 应输出「已是登记状态，无改动」。
3. 启动测试服（18001），登入一个测试账号，**先让客户端把资源更到 1.4.358**（底部资源版本号变化即完成）。这一步不能跳：装了时间指纹后，`res_ver` 仍是 1.4.356 的客户端调 `battle/start` 会拿到 `result_code=4050` 且 `asset_update=true`（`isStaleAbyssClient`，src/lib/abyss-time-revision.ts:51），这是「先更资源再进塔」的正确行为，不是 bug。
4. 进深渊连战，确认列表里出现 **重逢** 入口（资源包侧入口条目若尚未装，可先用 `select_folder` 直连验证：`rush_event/select_folder` with `rush_event_id=700102, folder_id=1`）。
5. 第 1 关带**错**队长开战 → 期望 `result_code=4050`，且进度未变（再拉 `/summary` 仍是第 1 层）。
6. 第 1 关带**对**队长（看 `assets/abyss-reunion/abyss_reunion_leaders.json` 的 `leaders["1"]`）→ 可开，结算后第 2 层解锁。
7. 直接请求第 3 层的 `battle/start` → 期望被拒（跳层）。
8. 队伍用 `party_id` ∈ {1000,2000,3000,4000,9001,10000} 开战 → 期望 4050（队伍名单为空的 fail closed）。
9. 逐层跑通后回看 `players_rush_events_played_parties` 与排行榜是否只记 700102、是否与 700099/700100 隔离。

**本机已验证 / 只剩服务器侧要验**：

| 项 | 状态 |
| --- | --- |
| 30 层数据、队长表、副标题 | 本机 ✓（逐字段回比 0 差异） |
| 补丁 16 成员 + 血量回读 ≤1e-6 | 本机 ✓（`verify_patch_output.py`） |
| 铺包后清单/标记/自检九项 | 本机 ✓（假部署根 `out/_stage2` 整跑过，已删） |
| 负向 7 例（坏配置必须被挡） | 本机 ✓（`out/abyss-reunion/negtest_verify_deploy.py`） |
| 补丁真能从服务端下载 | 本机 ✓（起 18001，`GET /patch/cn/asset-patch/active/pinball-1.4.356-1.4.358-1-reunion-tower.zip` → 200，4,116,718 B，sha256 与生成物一致） |
| 塔可进、队长锁、跳层、结算建进度 | **待 18001 实测**（上面 3–9 步） |
| 逐层独立编队是否工作 | **待实测**（见下） |

已知会在测试服暴露的硬风险：`partyCategoryForRushEvent(700102)` 落到通用 `RUSH`（客户端原生 helper 对未知事件的分类是 4），**逐层独立编队能否工作必须实测**；若不行，要么改客户端 helper，要么让 700102 复用 ABYSS_NORMAL 编队分类（服务端可改，但客户端分类由原生代码决定）。

### 12.1 跑的时候请顺手记下这几项

这些不是"过/不过"，而是决定第 6 步怎么做的事实：

1. **入口**：资源包里还没做 700102 的列表条目，客户端深渊连战页会出现几个入口？第二个（EX）之外有没有多出来的、或者空的第三格？（决定 §9 第 6 步要不要动 `event_list`/入口资源）
2. **难度标签**：如果能点进去，标签显示什么（普通/EX/？）。`abyssRecords` 里的难度枚举只有两档，多出来的会落到哪一档。
3. **编队**：第 1/2/3 层开战时客户端发给 `rush_event/battle/start` 的 `party_id` 分别是多少？是不是同一个？（同一个 = 客户端按 category 4 共用一支队 → "逐层独立编队"没生效）
4. **队伍分类**：`players_parties` 里这批队伍落在哪个 category（4 是通用 Rush；5/6 才是一/二期深渊）。
5. **资源版本**：进塔前客户端底部资源版本是否已经是 1.4.358；如果不是，`battle/start` 应该被 4050 挡住，这就是门闸在工作。

服务端能回答的部分（第 3、4 项 + 锁队长是否真的生效）跑完直接用脚本读库，别手抄：

```bash
node tools/inspect-reunion-run.cjs --db C:/startpoint-cn-test/.database/wdfp_data.db
```

它会打印每层记录的队长、与 `assets/abyss-reunion/abyss_reunion_leaders.json` 的比对、队伍落在哪个 category、
以及 2/3 号位是否全程同一批人。**关键推论**：只要第 2 层起记录的队长都等于设计表，就说明客户端确实允许逐层换队长
——若复用上一层的队长，`battle/start` 会回 4050，那一行根本不会写进 `players_rush_events_played_parties`。

6. **逐层纪录**：点得进逐层纪录页吗（`src/routes/cn/abyssRecords.ts` 的正则只认 700099/700100，700102 会被拒）。

### 12.2 这些红的不是你的问题（既有失败）

跑全量或相关用例时，下面两处会红，均已确认与本塔无关：

1. `tests/abyss-floor-records.test.cjs`「real finish updates global only for registered success」→ `{"error":"Bad Request","message":"No active quest to finish."}`（400）。把原文件还原 + 重编译后同样红。
2. `tests/content-exact-definition.test.cjs` 6 例：首例断言 `exact.length === 1056`，而 HEAD 的 `assets/content_catalog.json` 里带 `exactDefinitionEvidence` 的行是 **1173**（`git show HEAD:assets/content_catalog.json` 口径，工作区该文件无改动）。分支合并后目录比用例的冻结值新，属既有漂移。
