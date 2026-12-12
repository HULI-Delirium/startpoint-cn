# 附录2 · 接口契约（客户端 ↔ 服务端）

> 存档：一次性的逆向/交付记录，不是操作手册。上级：[iOS 客户端更新](../专题/客户端更新-iOS.md) ｜ 索引：[README](../README.md)

### 16.4 附录2 · 接口契约（客户端 ↔ 服务端）

> 原文：`docs/server-ops/客户端更新包/附录2_接口契约.md`

所有条目都是**实证**（从新二进制字符串/ABC 常量池直接读出），来源于 `new\Payload\worldflipper.app\worldflipper`。
标注"未证实"的条目没有证据支撑，不要当结论用。

---

#### 1. 主机与端口

| 用途 | 地址 | 证据 |
|---|---|---|
| 游戏主 RPC | `http://124.222.203.221` + `/api/index.php` | ABC 里 `getServerBasePath` / `/api/index.php` / `getServerApiPath` 同池；旧版的 `worldflipper.leiting.com/` 在新版**已不存在** |
| 雷霆 SDK | `http://<补零>@124.222.203.221:80/<原路径>`（124 条原地替换） | `url_hijack_table.txt` |
| 私服准入 | `http://124.222.203.221/client-admission/{challenge,prove0}`、`http://124.222.203.221/player-auth/{resume,logout}`、`/player-auth/<64hex>`、`/client-admission/9` | ABC 常量池（@0x96576xx 一带） |
| 地理上报 | `http://@127.0.0.1:1/cityjson?ie=utf-8`（主动废掉） | 同上 |

注意：SDK 侧走 **:80**，准入/游戏侧是**不带端口**的 `http://124.222.203.221`（即默认 80）。全链路 **明文 HTTP**（Info.plist `NSAllowsArbitraryLoads=true`）。

---

#### 2. 准入（StarPoint Admission）——socket 之前必须先过

协议标签 `SP-ADMISSION-1`，构建标识 `ios-184-admission-20260915`。

##### 2.1 调用顺序（ABC 字符串顺序即代码顺序）

```
POST http://124.222.203.221/client-admission/challenge   { protocol, platform }        → challenge + nonce
POST http://124.222.203.221/client-admission/prove0      { challenge, nonce, ... }     → grant
POST http://124.222.203.221/client-admission/handshake?                                 → sp_admission
     http://124.222.203.221/client-admission/9                                           （未见完整语义，疑似版本化别名）
POST http://124.222.203.221/player-auth/<64hex>          { previous_token, req }       → 登录（64hex = 构建密钥）
POST http://124.222.203.221/player-auth/resume           { ... }                       → 续期
POST http://124.222.203.221/player-auth/logout
```

##### 2.2 头与字段

| 类别 | 名称 |
|---|---|
| 请求头 | `x-sp-admission` / `X-SP-ADMISSION`、`x-sp-session` / **`X-SP-SESSION`** |
| 会话相关字段 | `sp_admission`、`client_admission`、`sp_session`、`previous_token`、`challenge`、`nonce`、`protocol`、`platform`、`listener`、`req`、`job`、`allowRetry`、`tries` |
| 服务端返回的时间字段 | `expires_in_ms`、`server_time`、`renew_after_ms`（注意 ABC 里写作 `renew_after_ms6`，末尾 6 疑为字段槽位/合并串）、`retry_after_ms` |
| 错误码 | `CLIENT_RETRY_LATER`、`FALLBACK`；重试判定正则 **`^CLIENT_|^RATE_LIMITED$`** |
| Content-Type | `application/json`（`/player-auth/` 处出现；admission 的 body 编码**未证实**） |

- `X-SP-SESSION` **只对匹配 `/api\/index\.php$` 的请求注入**（字符串池里 `nextApi` 与正则 `\/api\/index\.php$`、`x-sp-session`、`X-SP-SESSION`、`sp_session` 相邻）。
- 会话状态机类 `cn.admission:AdmissionSession` 的字段（即客户端内部状态）：`waiters`、`running`、`mustBind`、`epoch`、`grant`、`validUntil`、`renewAt`、`retryAt`。

##### 2.3 HMAC 构建密钥（64 hex，路径/签名的密钥材料）

| 构建标签 | 密钥 |
|---|---|
| `admission-20260915` | `9e5a0427f643227aaccb8a3f96b1e55dc845c5c069bd753f47a477eac225bd55` |
| `abyss-ex-20260917` | `5d40c46a67eec8ca021625edab4bee34dc2886618a82deec468748a7a59f828e` |
| `r1031-final-public-20261031` | `9a81ee4f5ed6fbcfbba35a94804d5489ecbcf65131b17c98e264d9a841813ad93` |
| `author-1043-20260924` | `eaac0f062349f6162b6f60973c6cc807e6c88628ef0f58f8b5fb7d05df961693` |

配套常量：`hmac`、`keyHex`、`sha`、`bytes`、`haxe.crypto.Sha256`、`haxe.crypto.Sha1`、校验正则 `^[a-f0-9]{64}$`。
**第 1 组密钥的证据最强**：`http://124.222.203.221/player-auth/9e5a0427f643227aaccb8a3f96b1e55dc845c5c069bd753f47a477eac225bd55` 是完整一条 URL。
四组密钥与构建标签的对应关系是按**字符串相邻**推断的（未证实谁对谁）。

---

#### 3. 版本 / 资源校验（服务端要配合的字段）

| 位置 | 内容 |
|---|---|
| `cn.asset:EmptyUpdate` | `client_asset_version`，校验正则 **`^\d+\.\d+\.\d+$`**（三段版本号）；类名字面量 `FilePrivateNS:EmptyUpdate` |
| `cn.content:ContentOperationsState` | `CACHE_CONTENT_RELOAD`、`CONTENT_CLIENT_RELOAD_MESSAGE`（客户端提示"活动与卡池配置已更新"）、`catalog_digest`、`globalVersions` |
| `cn.startpoint.startup` | 原生"安装指纹"（见 REPORT.md §4.2） |
| 错误文案 | "当前客户端版本已停止支持"、"暂时无法连接服务器"、"连接请求较多" |

---

#### 4. 雷霆 SDK 侧必须兜住的端点

原始域名全部被改写为 `124.222.203.221:80`，路径保持不变（见 `url_hijack_table.txt`）。服务端至少要能应答：

```
/login/            /pay/             /myip  /myip?project=gameCode
/sdk/              /sdk/v3-3/code_login_v2.do     /sdk/auth_login/...
/api/sdklog/report             /api/iplog/report        /api/device/report
/api/event_log/push            /api/heartbeat!report.action
/api/sdk_log!addActivateLog.action  /api/sdk_log!addRegisterLog.action  /api/sdk_log!addScreenLog.action
/api/auth_login/check_qualify  /api/micro/login/enter_info  /api/micro/micro_red/enter_position
/api/skan/query_detail         /asa/adservices/api      /area/config.json
/account_destroy               /account_retrieve/id_card.do   /user/bind_cid
/crm/vip/is_vip                /game_docking_new/savelog      /ip/getIpContry.do?ip=
/captcha/  /SDKCaptcha/AliCaptcha.html  /protocols/leiting/...  /sync_data
```

注意这些是 **Struts2 风格**路径（`!xxx.action`），返回体/表单结构需按雷霆 SDK 原协议（未逆，需抓包或从 `LTBundle.bundle` 里继续挖）。

`/sync_data` 那条 URL 带 `#account_id`、`shushu_app_id`、`shushu_report_url` 等字段，属**数数科技（ThinkingData）埋点**通道，可返回空 200。

---

#### 5. 游戏 API 面

- 唯一入口：`POST /api/index.php`，请求体带 `req`（接口名）与业务字段。
- 接口全集：`api_index.csv`（**163 组 / 532 个条目**，从 ABC 的 `pinball.remote.<组>.<方法>` 提取）。
- 线上字段顺序由 Haxe 序列化类型表决定：`__const` 偏移 ~94,077,513 起**明文**，两版相同；`resolveMap<N>` 的 N 决定字段顺序。**复刻 schema 时必须按序**，否则客户端解析错位。
- 请求/响应样例字段：见 `tools\remote_inputs.txt`（20 个 RemoteInput + 43 个 Response）。

---

#### 6. 存档同步（自制部分）

- 客户端侧：`cn.storage:LocalRecordIO`、`cn.profile:PlayerHistoryState`、`cn.carry:StageCarryState`、`cn.account:PlayerLogin`（`savedAccounts/persistAccounts/loadAccounts`）。
- 用户可见流程：**引继密码**（`inherit_password`）+ UID；绑定/解绑（`binding/rebind`）；`legacy_migration`（老存档迁移）；重置码/一次性绑定码由"服主"线下发放（见 186 条中文文案）。
- 服务端需要提供：账号创建/绑定码校验/引继密码校验/云端存档读写/存档历史（`PlayerHistoryState`）。

---

#### 7. 未证实 / 下一步

1. admission 请求体的编码（JSON vs 表单）与 `prove0` 的算法（SHA1/SHA256 混用，具体拼串未知）——**建议抓包**（全明文 HTTP，直接 tcpdump/mitm 即可）。
2. `/client-admission/9` 的确切语义（疑似版本号段）。
3. 四组 64hex 与构建标签的对应关系（相邻推断）。
4. 雷霆 SDK 的原协议结构（`/login/`、`/pay/`、`/sdk/` 的请求/响应），建议从 `LTBundle.bundle`（7.92 MB 资源）与二进制里的 ObjC 类（`PicAuditManager`、`PayCallBackBean`、`LTAccountCenterView`、`LTBaseView`）继续。
5. `client_asset_version` 服务端期望的具体取值（客户端只校验三段格式）。


---
