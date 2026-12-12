# 正式服现状与 11·15 发布事故

> 记录时间：2026-11-15 20:30（Asia/Shanghai）
> 适用对象：服主 / 运营值班 / 接手的 AI 助手
> 地位：**本文件是"现状"的权威口径**。`StarPoint-CN-服务器运营指导书.md` 是 2026-11-07 的快照，两者冲突时以本文件为准；本文件已把冲突点回写进指导书 §7.2 / §8 / §9。

---

## 0. 一页结论

| 问题 | 答案 |
|---|---|
| 正式服在跑什么 | 本仓 `startpoint-cn` 的服务端代码，资源版本 **1.4.356**，manifest 140 条边 |
| 客户端从哪下资源 | **上游作者的 R2 桶** `https://r2.kulo323.site/patch/cn`，服务器只提供 manifest 与 API |
| 我们自己能发补丁边吗 | 能，但**必须让包在 R2 或本机白名单里**，否则客户端 404 → 弹「发生了意想不到的错误」 |
| 测试服还用吗 | 已关停（175）。上线前验证改为"本机 + 正式服低峰灰度"，口径见 §1.2 |
| 还走 GitHub PR 吗 | 不走。kulo 仓我们只有读权限（403），PR #1 已关闭；正式服由本机 RDP 手工推 |
| 11·15 出了什么事 | 推 1.4.357（光杰拉德月耀一闪削弱）→ 全服客户端无法登录 → 约 10 分钟内回滚，已恢复 |
| 现在能再推吗 | 能，但先按 §4/§5 走；1.4.357 这条内容目前**暂缓、等累积成批** |

---

## 1. 三套环境

### 1.1 正式服（唯一线上）

| 项 | 值 |
|---|---|
| 机器 | 腾讯云 Windows，公网 `124.222.203.221`，内网 `10_0_0_15` |
| 部署目录 | `C:\startpoint-cn` |
| 端口 | 8001 HTTP（游戏 API + `/admin` 后台 + `/patch` 资源）、8003 TCP（联机）、8000 国际服入口（基本不用） |
| 启动 | `start-cn-production.bat`；看前台日志 `start-cn-console.bat` |
| 日志 | `C:\startpoint-cn\.logs\cn-server-*.log`（**不是** `logs\`） |
| 资源版本 | `.cdn/` 链尾 **1.4.356**；`assets/asset-patch/manifest.json` 的 `cdn_version=1.4.356`，140 条边（1.4.55 → 1.4.356） |
| 差分包 | `assets/asset-patch/active/` 里从 1.4.95 起全部在；另有 `.cdn/cn/archive-{common,medium,android,ios}-diff/` |
| 客户端下载源 | `.env` → `CDN_BASE_URL="https://r2.kulo323.site/patch/cn"`（灰的 Cloudflare/R2 桶） |
| 数据库 | `.database/`（SQLite），每日备份任务在 |
| 访问方式 | 只有 RDP，**没有 SSH**；所有命令在线上 PowerShell 里手工执行 |

### 1.2 测试服（已关停）

- 原测试服是 175 环境，服主已关停。**"先在测试服上线"这条门禁事实上已经不存在**，但指导书 §7.2 与 §9 仍写着它，按 §5 的替代流程走。
- 现阶段验证顺序：本机 `node out/cn-server.js` 起一套等价环境 → 自己客户端连本机 → 通过后再在正式服低峰（凌晨）灰度。
- 唯一例外：**只改 `data/*.json` 或后台开关**这类不进客户端资源的改动，不需要走资源链，风险低得多。

### 1.3 本机开发环境

| 项 | 值 |
|---|---|
| 检出 | `D:\dsh-work\repos\startpoint-cn`，分支 `merge-kulo-1.4.356` |
| 链 | 与正式服同为 1.4.356；但本机 `assets/asset-patch/manifest.json` 里多一条**本地测试边** `pinball-1.4.356-1.4.357-1-11151909.zip`（`candidate_only=true`），共 141 条——它只在本机，正式服没有它 |
| 基线 store | `D:\dsh-work\store-131`（重建的 1.4.131 基线，146,403 文件 / 10.87 GB），`wf view`/`wf publish` 都读它 |
| 全量 store | `D:\dsh-work\store-rebuild`（1.4.356 全量，148,207 文件 / 11.0 GB） |
| profile | `mod-tools/profiles/local.json`：`paths.store` 指向 `store-131/production/upload`，另加绝对路径 `paths.store131`（相对路径会被解析成 `D:\store-131` 而失败） |

> 背景：`wf-store` 与 `wf-store-mod` 都缺成员 `5a13bb9e0c2bf94e60970d24e39f8b3e715a8933`，灰那边也没有。解法不是补这个文件，而是用官方链重建 1.4.131 基线，让 `wf view` 从 active 的 zip 里取内容。

---

## 2. 与灰（Ku1o / yu-echo）的关系

| 项 | 事实 |
|---|---|
| 灰是谁 | 上游 `startpoint-cn` 项目的维护者，管正式服仓库与 R2 桶 |
| 正式服仓库 | `yu-echo/startpoint-cn-kulo`（public，**我们无写权限，push 返回 403**） |
| 历史流程 | 测试服上线 → `release/<活动或版本段>` 分支 → 对 kulo 开一个 PR → 灰合并并配安卓包（见指导书 §7.2） |
| 现状 | 该流程**已停用**：fork 到 `HULI-Delirium/startpoint-cn-kulo` 后开的 PR #1 已被服主关闭；服主已从灰手里接管运营 |
| 本地 kulo clone | 留着 `abe5908`（1.4.259 边）的 commit，但**与真实服务器版本对不上，已作废**，不要拿它当基线 |
| 我们与灰的边界 | 不改 kulo 仓、不动 R2 桶内容（除非拿到权限）、不对外分发官方 APK/原始资源；GPL-3.0 义务不变 |

**文档口径过时点**：`docs/mod/测试服与正式服差异.md`（最后更新 2026-10-28）说"正式服在 1.4.136、至少还要补 1.4.220–1.4.258"。**实测正式服链尾就是 1.4.356**（2026-11-15 核对 manifest 与 active 目录）。该文件只当"哪些内容只在测试服"的参考，版本号部分不要信。

---

## 3. 11·15 事故：1.4.357 边上线 → 全服客户端报错

### 3.1 目标与产物

- 内容：光杰拉德（149999）队长技「月耀一闪」削弱——当前生命 5% → 2.5%，删「每发动一次再 +1%」与「<5% 直接击败」。
- 产物：`pinball-1.4.356-1.4.357-1-gerald-moon-nerf-prod.zip`（3695 B，2 个成员，sha256 `9fc301d2dee662db189ad50c2b76e7a4a5c732647217727e49961219b4fa0792`），entry id `gerald-moon-nerf-1.4.357`，`version=1.4.357`、`depends_on=1.4.356`、`enabled=true`。
- 脚本：`docs/deploy/push-edge-1.4.357.ps1`（v1，整表 `ConvertFrom-Json`/`ConvertTo-Json` 重写）与 `push-edge-1.4.357-v2.ps1`（v2，原文 splicing 插入 + 写后自校验，**未使用**）。

### 3.2 时间线

| 时间 | 事件 |
|---|---|
| 19:56 | v1 脚本在服务器执行成功：备份 `manifest.json.bak-20261115-195622`，加入 1.4.357 entry，写入 zip |
| 19:57 | 重启服务端 |
| 20:00 前后 | 玩家反馈**无法登录**；服主自己用客户端试：提示约 1MB 数据更新 → 进下载界面 → 弹「**发生了意想不到的错误，返回界面**」 |
| 20:05 | 回滚：撤 entry、删 zip，恢复 manifest 备份 |
| 20:05 之后 | 同一个账号客户端登录**立即恢复正常** |
| 20:10–20:21 | 我用 curl 从外网探针，定位到"包不在 R2" |

### 3.3 现象与排除

| 观察 | 结论 |
|---|---|
| 回滚后同客户端立刻正常 | 问题不在客户端、不在账号、不在数据库 |
| 报错发生在回滚**之前** | 不是"回滚赶上下载"的偶发，是这条边真的下发失败 |
| 服务端日志片段全是 200 | 服务端自身的 API 与静态路由正常；控制台那批红字未定位到，但**不是**登录失败的原因 |
| 141 条边逐条比对，除新 entry 外零字段变化 | v1 的 `ConvertTo-Json` 重写没有损坏 manifest |
| `ConvertFrom-Json` 报「应在":"或"}"」 | **假警报**：PowerShell 5.1 读 UTF-8 文件没加 `-Encoding UTF8`，按 GBK 解了。本机已原样复现（错误码 (275)/(391) 都是这个） |

### 3.4 根因（代码级）

1. 客户端所有下载地址都由 `CDN_BASE_URL` 拼出来：`src/routes/cn/asset.ts:40-50`、`:76-80`（`getCdnBase`：有 `CDN_BASE` 就用它，否则 `http://<host>/patch/cn`）。
2. 差分包列表在 `src/routes/cn/asset.ts:375-423`（`buildDiffList`）生成，`location` 固定拼 `asset-patch/active/<filename>`，前缀用 `patchBase`；**只有**命中 `LOCAL_PATCH_AFTER` 或 `LOCAL_PATCH_FILES` 时才换成 `LOCAL_PATCH_BASE`，否则就是 `CDN_BASE_URL`。
3. 正式服 `.env` 里 `CDN_BASE_URL="https://r2.kulo323.site/patch/cn"`，而我们只把 zip 放在本机 `assets/asset-patch/active/`。
4. 外网实测：R2 上老包 `pinball-1.4.355-1.4.356-1-epuration-gacha-restore.zip` → 200；我们的 `pinball-1.4.356-1.4.357-1-gerald-moon-nerf-prod.zip` → **404**；本机 `http://124.222.203.221:8001/...` 同名包 → 200。
5. 客户端拿到 404 → 资源更新失败 → 弹通用错误「发生了意想不到的错误，返回界面」。

> 补充：`getRequiredPatchArchives`（`asset.ts:210-258`，抛 503 `IncompleteAssetUpdateError`）**没有任何路由调用**，不是本次原因；`parseDiffArchiveName`（`:267-271`）能正确解析我们的文件名，也不是原因。

### 3.5 回滚（已验证）

```powershell
# 服务器上执行（PowerShell，5.1 也要带 -Encoding UTF8）
$root = "C:\startpoint-cn"
Copy-Item "$root\assets\asset-patch\manifest.json.bak-20261115-195622" "$root\assets\asset-patch\manifest.json" -Force
Remove-Item "$root\assets\asset-patch\active\pinball-1.4.356-1.4.357-1-gerald-moon-nerf-prod.zip" -ErrorAction SilentlyContinue
# 校验
$m = Get-Content "$root\assets\asset-patch\manifest.json" -Raw -Encoding UTF8 | ConvertFrom-Json
"cdn=$($m.cdn_version) count=$($m.patches.Count)"
# 期望：cdn=1.4.356 count=140
```

回滚后状态已核实：`cdn=1.4.356`、140 条边、无 1.4.357 entry、zip 已删。

### 3.6 为什么回滚后"立刻"恢复

目标版本回到 1.4.356 后，`computeAssetTarget` 不再要求任何新包，客户端直接把 full/diff 判成空 → 不下载 → 正常进游戏。这也反证了问题出在"这条边要下载的包拿不到"。

---

## 4. 分发规则（以后必须遵守）

### 4.1 结论先行

**自己加的补丁边，zip 必须出现在客户端能访问的地方。** 只有两个地方算数：

1. R2 桶 `https://r2.kulo323.site/patch/cn/asset-patch/active/<zip>`（需要桶写权限，目前我们没有）；
2. 本机 `assets/asset-patch/active/<zip>` + `.env` 里把它列进 `LOCAL_PATCH_FILES`（或把版本段列进 `LOCAL_PATCH_AFTER`）。

服务器上"有 zip"但 R2 上没有 = 客户端 404 = 全服报错。这次就是。

### 4.2 三条路线

| 路线 | 配法 | 代价 | 适合 |
|---|---|---|---|
| A. 白名单（推荐临时） | `.env`：`LOCAL_PATCH_BASE_URL="http://124.222.203.221:8001/patch/cn"`、`LOCAL_PATCH_FILES="a.zip,b.zip"` | 每加一条边就要把文件名加进白名单，**忘了就再 404 一次** | 少数几条边、灰度 |
| B. 版本段全量 | `.env`：`LOCAL_PATCH_BASE_URL=...`、`LOCAL_PATCH_AFTER="1.4.356"` | 1.4.356 之后所有包都从本机出，3 Mbps 上行要自己扛 | 从此自己发版 |
| C. 根治 | 把包同步进 R2；或把 `CDN_BASE_URL` 迁到自有域名/对象存储 | 要桶权限，或要备案域名 + 反代 + 证书 | 长期 |

> 三者都要**重启服务端进程**才生效（`CDN_BASE_URL`/`LOCAL_PATCH_*` 是启动时读的）。

### 4.3 发布前后必做的探针（30 秒）

```bash
# 1) 从"客户端视角"看包是否可达（必须 200，且 Content-Length 与本地 zip 一致）
curl -sI "https://r2.kulo323.site/patch/cn/asset-patch/active/<你的zip名>" | head -1
# 2) 本机路由是否可达
curl -sI "http://124.222.203.221:8001/patch/cn/asset-patch/active/<你的zip名>" | head -1
# 3) manifest 是否已含新版本（R2 上那份是本机 manifest 的镜像，旧了也没关系，客户端只看 get_path 返回）
curl -s "https://r2.kulo323.site/patch/cn/asset-patch/manifest.json" | head -c 200
```

第 1 条返回 404 且第 2 条 200 → 必须配 `LOCAL_PATCH_FILES`，否则别重启。

### 4.4 白名单纪律

- 白名单里的文件名是**写死的字符串**，下一条边文件名不同（序号/名字都会变），**必须追加**，不要覆盖。
- 11·15 事故时 `.env` 曾追加过两行白名单（`LOCAL_PATCH_BASE_URL` + `LOCAL_PATCH_FILES=pinball-1.4.356-1.4.357-1-gerald-moon-nerf-prod.zip`，备份 `.env.bak-20261115-2020`）。这个包已删，所以两行现在**不生效也无害**；但下次推送前要么改成新文件名，要么先删掉，别让配置里躺着一堆指向不存在的包。
- 纯 `data/*.json`、后台开关这类改动不经过资源链，**不需要**白名单。
- 只改 manifest 不改 zip、或只放 zip 不登记 manifest，客户端都拿不到；两个都要。

---

## 5. 正式服发布检查清单（替代指导书 §9 的旧版）

**发布前**

- [ ] 改动只涉及一层（数据 / 补丁边 / APK），没有混着上
- [ ] 本机 `node out/cn-server.js` 起过等价环境，自己客户端验证：登录 → 进关 → 结算 → 领奖
- [ ] 备份 `assets/asset-patch/manifest.json`（带时间戳）与要改的 `.env`
- [ ] 新 zip 已放进 `assets/asset-patch/active/`，manifest 已加 entry（`depends_on` 对得上链尾）
- [ ] **§4.3 的三条 curl 探针都过**（R2 200，或本机 200 且已进 `LOCAL_PATCH_FILES`）
- [ ] 挑凌晨 2–5 点低峰；提前在群里说一声

**上线**

- [ ] 重启进程（`start-cn-production.bat` 或先 `start-cn-console.bat` 看启动日志）
- [ ] 启动日志无 `[ERROR]` 刷屏
- [ ] 自己账号登录 → 客户端拉到新资源 → 进一局战斗 → 结算
- [ ] 30 分钟内盯玩家反馈与 `.logs`

**回滚（异常时，5 分钟内）**

- [ ] 恢复 manifest 备份、删新 zip（若配了白名单，同步删那一行）
- [ ] 重启；自己账号验证能登录
- [ ] 在群里说明"已回滚，问题定位中"

---

## 6. 当前待发布内容（截至 2026-11-15 20:30）

| 内容 | 状态 | 阻塞 / 备注 |
|---|---|---|
| 光杰拉德 149999「月耀一闪」削弱 | 边已构建、**已回滚**，暂缓 | 等累积成批；文案部分被能力闸门拦（见 §7） |
| 平衡表 17 项（水杰拉德 6、光杰拉德 3、五重画龙 1、八岐超级+ 4、镇魂歌地狱 2） | 只做了 149999 一项，其余未动 | 服主决定"累积后一起推"；逐条映射与批次建议见 `docs/mod/平衡/平衡调整汇总-20261115-待办.md`；八岐 P4 可能触发客户端重编 |
| 深渊连战：重逢（700102，30 关锁队长） | 设计表已填、校验器待适配顿号 | 需要新事件 ID 的客户端门禁（装备白名单/编队分类/详情范围），见 `docs/systems/abyss-reunion-design.md` |

---

## 7. 本机工具链现状与坑

- **发布边**：`wf_publish.py --tables "<成员路径1>,<成员路径2>"` 只写 `.cdn/cn/archive-*-diff/` 与 `assets/asset-patch/active/` 之外的 CDN 目录，**不更新** `assets/asset-patch/manifest.json`。正式服要手动放 zip + 登记 entry。
- **能力闸门**：按"整表"判定。改 `custom_ability_string.orderedmap`（角色技能文案）会因历史行缺 `client.ball.pf_action@1`、`client.summon.flip_pf@1`、`equipment-awakening-material-v1`、`leader-unlock-v1/v2`、`pf-lv4-data-v1` 被整体拦下，四个 profile 都一样。→ 文案类改动目前走不通整表重发，需要另想办法（局部替换 / 等闸门放开 / 客户端侧改）。
- **PowerShell 编码**：读 UTF-8 文件一律 `Get-Content -Raw -Encoding UTF8`；写 `.env` 用 `[System.IO.File]::AppendAllText($p, $s, (New-Object System.Text.UTF8Encoding($false)))`。否则中文和引号会乱。
- **zip 权限**：我们的成员权限 0o600，历史可用包是 0o644；压缩方式与成员路径一致，实测客户端仍失败原因不在权限，但下次生成时顺手统一成 644 更保险。
- **store**：`wf view`/`wf publish` 用 `store-131`；`wf deliver` 需要 `--baseline-manifest` 与 `--base-store`，且 baseline view 的 effective tip 必须等于 `from_version`。

---

## 8. 未决事项

1. **分发走哪条**：白名单（A）还是 `LOCAL_PATCH_AFTER`（B）还是迁自有 CDN（C）。在定下来之前，每发一条边都要手工确认探针。
2. **R2 写权限**：能否从灰那里拿到桶的写权限（或让灰代传）。拿到就回到路线 C 的"同步进 R2"。
3. **文案边**：能力闸门怎么过，或改用别的通道（客户端补丁 / 只改 DSL 不改文案）。
4. **成批节奏**：平衡表 17 项打算一次推还是分 2–3 批；每批都要单独走 §5。
5. **是否恢复测试服**：如果不恢复，§5 的"本机等价环境"就是唯一门禁，必须每次都做。

---

## 9. 变更记录

| 日期 | 变更 |
|---|---|
| 2026-11-15 | 首版：正式服现状、与灰的关系、1.4.357 事故复盘、分发规则、发布清单 |
