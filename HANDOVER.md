# 交接说明（HANDOVER）

> 这是《世界弹射物语》国服（雷霆）非官方服务端 StarPoint CN 的**完整交接仓库**。
>
> **两种接手方式，任选其一先读：**
> - **只会用 Agent 干活** → 先读 [`docs/HANDOVER-PLAYBOOK.md`](docs/HANDOVER-PLAYBOOK.md)：心智模型、仓库索引、发边方法论、六条 SOP、和 Agent 协作的验收协议、12 条真实事故。
> - **要动手改东西** → 先读 [`docs/server-ops/开工必读.md`](docs/server-ops/开工必读.md)：六条铁律，每一条都真出过事故。

## 一、仓库组成

| 仓库 | 内容 |
|---|---|
| **本仓库** `startpoint-cn` | 服务端源码、资源表、补丁链清单、客户端 APK 补丁与构建脚本、运营/设计文档、诊断与部署脚本 |
| [`startpoint-cn-mod-tools`](https://github.com/HULI-Delirium/startpoint-cn-mod-tools)（子模块，挂载在 `mod-tools/`） | 离线工具链：表读写、CDN 打包、角色/词条生成、wiki 前端、发布工具 |

拉取时记得带子模块：

```bash
git clone --recursive https://github.com/HULI-Delirium/startpoint-cn.git
# 已经克隆过的：
git submodule update --init --recursive
```

## 二、从零拉起

1. **Node.js ≥ 24**（`package.json` 的 `engines` 要求），`npm ci`。
2. **复制 `.env.example` 为 `.env`**，至少填 `ADMIN_PANEL_PASSWORD`；测试服常用 `CN_LISTEN_PORT=18001`、`CDN_DIR=.cdn/cn`。
3. **CDN 资源**：仓库不含 `.cdn/`（约 11 GB 的官方 CDN 镜像与解包产物）。自行准备后放到 `.cdn/cn`，或改 `CDN_DIR`/`CDN_BASE_URL` 指向已有镜像。
4. **构建并启动**：

   ```bash
   npm run build        # 编译 TypeScript → out/
   npm run dev:cn       # 构建并启动国服（默认 8001；测试服 18001）
   ```

   后台管理界面在 `/admin`（需要 `web/dist`，`npm run build:admin` 生成）。
5. **数据库**首次启动自动建在 `.database/`，旧存档与账号数据不在仓库里（见第四节）。

## 三、文档入口（按需读，不要通读）

- [`docs/server-ops/开工必读.md`](docs/server-ops/开工必读.md) —— 开工顺序、六条铁律、失败码速查。**先读这一篇。**
- [`docs/server-ops/README.md`](docs/server-ops/README.md) —— 场景 → 手册索引。
- [`docs/server-ops/发布与补丁.md`](docs/server-ops/发布与补丁.md)、[`排障手册.md`](docs/server-ops/排障手册.md)、`专题/`、`存档/` —— 发布流程、排障、客户端更新、存档工具。
- [`docs/mod/平衡/`](docs/mod/平衡) —— 各批平衡改动与发版计划；`docs/mod/设计/` 角色设计稿。
- `mod-tools/docs/` —— 工具链自身的 guide(操作) 与 experience(踩坑) 两类文档。

## 四、**没有**进仓库的本地内容（有意为之）

本仓库是**内容快照**（新建历史，不含旧仓库 1.9k 次提交；旧历史仍在 `kuronzzhan-droid/startpoint-cn`）。

| 路径 | 原因 |
|---|---|
| `.env` | 含管理员密码等口令，公开仓库不能带 |
| `.cdn/`（≈11 GB） | 官方 CDN 镜像与解包产物，体积过大，可从官方 CDN 重建 |
| `assets/asset-patch/` 下 **>5 MB 的 51 个补丁 zip**（合计约 820 MB） | 传输受限；这些都是历史官方/整合补丁包，旧仓库 [Releases](https://github.com/kuronzzhan-droid/startpoint-cn/releases) 已有。**你自己构建的小边（深渊重逢全部 4 MB 以内的包）都已入库** |
| `.database/`、`.logs/`、`.migration-backups/` | 玩家数据与运行日志，含个人信息 |
| `docs/cn-traffic/` | 抓包记录，可能含真实 token / PII |
| `out/`、`node_modules/`、`web/dist/` | 构建产物，按需生成 |
| `assets/gacha_odds/`、`tmp/`、`assets/*.json.bak-*`（部分） | 临时产物 |

这些内容仍保留在原开发机上；接手方如需其中某项，请向原维护者索取。

## 五、当前状态（截至 2026-12-14）

- **仓库里的 `assets/asset-patch/manifest.json` 链尾是 1.4.357**（`cdn_version` 1.4.356，`enabled` 135 条，无 `candidate_only` 的候选包不计入线上）。这是开发树的快照。
- **测试服实际链尾已到 1.4.416**（在服务器上，不在本仓库）。两者差异、以及为什么仓库落后于服务器，见 [`docs/mod/测试服与正式服差异.md`](docs/mod/测试服与正式服差异.md)；同步方法见 [`docs/mod/灰拉取说明.md`](docs/mod/灰拉取说明.md)。
- 客户端 Android 测试包 **v16（关卡详情 / 无排行榜）**，构建与签名方法见 [`docs/server-ops/专题/客户端更新-安卓测试包.md`](docs/server-ops/专题/客户端更新-安卓测试包.md)。
- 「深渊连战·重逢」(rush_event **700102**) 30 层已全量上线：独立活动、不锁船、后台可开、兑换商店 13 件商品已开、30 层首通奖励已接。详细记录见 [`docs/mod/平衡/交接-20261122-深渊重逢入口与内容运营.md`](docs/mod/平衡/交接-20261122-深渊重逢入口与内容运营.md)。
- 已知待办：
  1. 第 18 战 **C8016**（召唤小怪的开火特效未预载）—— 修法方向：在空余敌人槽放入同属性哑元单位强制预载，或把特效写进 `.cdn` 实体表；细节见 `docs/server-ops/开工必读.md` 第六节。
  2. `assets/asset-patch/manifest.json` 里有两组**同序号重复包**（1.4.391→392、1.4.413→414），客户端只会取其一，需要择一禁用。
  3. 后台橙色横幅「关联资料尚未完成核验」对应 `content_discovery` 关系索引，不影响开局与商店。

## 六、许可

上游项目见 [`docs/UPSTREAM-README.md`](docs/UPSTREAM-README.md)、[`LICENSE`](LICENSE)、[`NOTICE`](NOTICE)。
本项目为**非官方粉丝项目**，与雷霆游戏 / World Flipper 官方无关；仅供学习与技术研究，请勿用于商业用途。
