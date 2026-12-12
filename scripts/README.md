# StarPoint-CN 运营排查脚本

只读/写库前备份的运维小工具，配合 `docs/server-ops/` 里的运营指导书使用。
全部在**服务端目录**（含 `.database\` 的那个，线上是 `C:\startpoint-cn`）里运行：

```bat
cd /d C:\startpoint-cn
node scripts\diagnose-player.cjs 642488416
```

| 脚本 | 作用 | 会写库吗 |
| --- | --- | --- |
| `diagnose-player.cjs` | 按 UID 解析 viewer→account→player，打印玩家行、active quest、幻想连战进度、登录会话、默认角色 | 否 |
| `diagnose-parties.cjs` | 打印 party_slot 解析、队伍分组完整性、队伍里引用但玩家未拥有的角色 | 否 |
| `profile-player.cjs` | 对 80 张带 `player_id` 的表做列级统计（nulls/min/max/distinct），标出超出 32 位或非整数的值 | 否 |
| `clear-stuck-quest.cjs` | 删除卡住的 `players_active_quests` 行（按 player_id + play_id 精确匹配） | 默认否，`--apply` 才写 |
| `reset-mode15-run.cjs` | 重置幻想连战（mode15）当前这一轮，等价于服务端 `resetMode15RunSync()` | 默认否，`--apply` 才写 |

两个写入脚本都会先 `VACUUM INTO .database\wdfp_data.backup-<UTC>.db` 做一致性备份，
再在一个事务里改，失败整事务回滚；改完**不需要重启服务**（读路径无缓存）。

## 常见用法

```bat
:: 看某人的幻想连战运行态（find 卡关/卡登录时先跑这个）
node scripts\reset-mode15-run.cjs 642488416

:: 确认要删的行没问题后再落库
node scripts\reset-mode15-run.cjs 642488416 --apply

:: 卡在某个关卡进不去大厅：清掉那条 active quest
node scripts\clear-stuck-quest.cjs 642488416 --apply

:: 找不到异常值时，做坏号 / 好号的列级统计对比
node scripts\profile-player.cjs 642488416 642286638 --out C:\Users\Administrator\Desktop\profile.json
```

`reset-mode15-run.cjs` 只删「本轮」数据：协力/困难协力关卡进度、played-party 标记、
cleared-folder 标记，并把 `players_rush_events` 的 active folder 复位到 1；
单人通关历史（`players_quest_progress` 里的 rush 关卡行）保留。
