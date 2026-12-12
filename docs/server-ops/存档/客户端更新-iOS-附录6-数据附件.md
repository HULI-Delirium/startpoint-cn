# 附录6 · 数据附件（清单 / 结构 / 摘录）

> 存档：一次性的逆向/交付记录，不是操作手册。上级：[iOS 客户端更新](../专题/客户端更新-iOS.md) ｜ 索引：[README](../README.md)

### 16.8 数据附件（清单 / 结构 / 摘录）

全部原始文件在 `docs/server-ops/客户端更新包/`。下表是每个文件的用途与结构；除 `数据D`（1.9 MB）外都只有几十 KB，可直接打开。

| 文件 | 行数 | 说明 | 结构 |
|---|---|---|---|
| `基线.json` | 20 | 两版构建基线：大小/md5/ncmds/段数、15 个注入段、VA 差值、签名参数、包内条目数与改动文件数 | JSON |
| `数据A_457条跳转表.csv` | 458 | 457 条调用点跳转表：callsite_VA → target_VA、目标段、kind、解析备注 | CSV，表头 `callsite_VA,target_VA,target_seg,kind,resolution` |
| `数据B_URL替换表.txt` | 124 | 124 组 URL 等长替换（左=官方，右=私服；右侧用前导零/路径补位维持字节长度） | 两列纯文本，`旧 \| 新` |
| `数据C_接口清单.csv` | 164 | 163 组远端接口清单：group、method、出现次数、样例类型名（pinball.remote.*） | CSV，表头 `group,method,count,sample_types` |
| `数据D_新增字符串.txt` | 36,056 | 按 15 个注入段逐段列出的全部新增字符串（36,055 行；1.9 MB，体积原因正文只摘录开头） | 按 `### <段> va ... size ... strings ...` 分组，行内 `地址  字符串` |
| `数据E_方法报文长度.json` | 262 | 每个远端方法的报文字节长度（`{"methods": {"payment.finish": 48, …}}`） | JSON |
| `数据G_字符串差异.txt` | 204 | 新旧包可打印字符串差异统计：新增 1318 / 移除 131，按 class 分组（other/path/url/dotted） | 纯文本统计 |

#### 16.8.1 `基线.json`（全文）

```json
{
  "note": "Baseline of the two known builds. Compare a repacked IPA against the 'new' numbers.",
  "builds": {
    "old": {
      "label": "1.8.4 (leiting)",
      "binarySize": 108757200,
      "binaryMd5": "cdeeaf8397c15142fc06a0721c6c4e86",
      "ncmds": 67,
      "segments": 4,
      "abcHeadersInConst": true
    },
    "new": {
      "label": "1101 (kulo/private)",
      "binarySize": 280558224,
      "binaryMd5": "a0abaf0d8c5f1f775553260197eef06c",
      "ipaSize": 185734455,
      "ipaMd5": "89046644179d7ae8b123905e79494af1",
      "ncmds": 82,
      "segments": 19
    }
  },
  "injectedSegments": [
    [
      "__LENS",
      "0x106524000",
      9158656
    ],
    [
      "__ABYAUTO",
      "0x106de0000",
      5701632
    ],
    [
      "__CNUPDATE",
      "0x107350000",
      5849088
    ],
    [
      "__CNACCT",
      "0x1078e4000",
      2834432
    ],
    [
      "__HUDSTATE",
      "0x107b98000",
      16384
    ],
    [
      "__CNCACHE",
      "0x107b9c000",
      5750784
    ],
    [
      "__CNCTAB",
      "0x108118000",
      2834432
    ],
    [
      "__CNRECORD",
      "0x1083cc000",
      5734400
    ],
    [
      "__CNRCTAB",
      "0x108944000",
      2834432
    ],
    [
      "__CNSHOP",
      "0x108bf8000",
      5734400
    ],
    [
      "__CNSHTAB",
      "0x109170000",
      2834432
    ],
    [
      "__CNADMIT",
      "0x109424000",
      5816320
    ],
    [
      "__CNADTAB",
      "0x1099b0000",
      5701632
    ],
    [
      "__CNRECIO",
      "0x109f20000",
      57049088
    ],
    [
      "__EQFIX",
      "0x10d9d8000",
      49561600
    ]
  ],
  "vaDeltas": {
    "__TEXT/__DATA": "0x100000000",
    "injected": "0x100070000",
    "__EQFIX/__LINKEDIT": "0x1004c0000"
  },
  "signature": {
    "codeLimit": 106045280,
    "identifier": "com.leiting.wf",
    "teamID": "RUH384Q4E8",
    "hashType": "sha1",
    "pageSize": 4096,
    "nCodeSlots": 25890,
    "superblobs": 6
  },
  "strings": {
    "privateIp": "124.222.203.221",
    "privateIpTotal": 490,
    "privateIpWithScheme": 113,
    "legacyHostResidual": "worldflipper.leiting.com (24x, weibo referer param only)"
  },
  "package": {
    "entries": 3568,
    "changedFilesOldToNew": 9,
    "assetsUnchangedMd5": "406fcc687e7aad3c9c2ff351d3977fa6"
  }
}
```


#### 数据A_457条跳转表.csv

调用点跳转表：`callsite_VA` 是被 hook 的位置，`target_VA`/`target_seg` 是跳去的注入段地址。

```
# callsite_VA,target_VA,target_seg,kind,resolution
4296090352,0x107b9e6c0,__CNCACHE,B,
4310218080,0x106d91c70,__LENS,B,
4310953200,0x106cb20b0,__LENS,B,
4311892420,0x106ddfb70,__LENS,B->tramp,-> 0x10e7f4a60 (__EQFIX)
```


#### 数据B_URL替换表.txt

URL 等长替换对；右侧用前导零（如 `http://0000000@…`）或路径补位把长度补齐，替换后总字节数不变。

```
https://skyeye.leiting.com/                                              | http://@124.222.203.221:80/
https://testloginbeta.leiting.com/                                       | http://0000000@124.222.203.221:80/
https://login.leiting.com/                                               | http://124.222.203.221:80/
https://testmemberbeta.leiting.com/                                      | http://00000000@124.222.203.221:80/
https://member.leiting.com/                                              | http://@124.222.203.221:80/
https://testpaybeta.leiting.com/                                         | http://00000@124.222.203.221:80/
```


#### 数据C_接口清单.csv

远端接口清单：`group`/`method`/出现次数/样例类型名，用于对齐服务端实现范围。

```
group,method,count,sample_types
activeMission,receive,4,pinball.remote.activeMission.receive.ActiveMissionReceiveDummyRemoteFpinball;pinball.remote.activeMission.receive.ActiveMissionReceiveRealRemote;pinball.remote.activeMission.re
activeMission,receiveIncentive,3,pinball.remote.activeMission.receiveIncentive.ActiveMissionReceiveIncentiveDummyRemote;pinball.remote.activeMission.receiveIncentive.ActiveMissionReceiveIncentiveRealR
agreement,AgreementRemoteInputVpinball,1,pinball.remote.agreement.AgreementRemoteInputVpinball.remote.activeMission.receiveIncentive.ActiveMission
assistant,AssistantRemoteInput9pinball,1,pinball.remote.assistant.AssistantRemoteInput9pinball.remote.asset.versionInfo.AssetVersionInfoResponse1p
```


#### 数据D_新增字符串.txt

按注入段分组的字符串全量清单（36,055 行）。**全文见归档文件**，这里只摘开头。

```
### __LENS va 0x106524000 file 0x64b4000 size 9158656 strings 64955
  0x106528824  vH7B
  0x10652884f  ?UUUUUU
  0x1065288aa  tLDp
  0x10652892c  MbP?H
  0x10652896f  ?UUUUUU
```


#### 数据E_方法报文长度.json

每个远端方法的报文字节长度，可用来校验编解码。

```
{
 "methods": {
  "payment.finish": 48,
  "common.const": 120,
  "common.user": 48,
  "common.overflow": 72,
  "common.mission": 48,
  "common.equipment": 72,
```


#### 数据G_字符串差异.txt

新旧包字符串差异统计（新增 1318 / 移除 131），按 class 分组。

```
unique printable strings old 109704 new 110891 added 1318 removed 131
added by class: [('other', 1191), ('path', 54), ('url', 46), ('dotted', 27)]
removed by class: [('url', 120), ('path', 10), ('other', 1)]

=== ADDED URLS (46)
  http://0000000000000@124.222.203.221:80/sync_data
  http://000000000@124.222.203.221:80/
  http://00000000@124.222.203.221:80/
```

---

> 本节结束。日常操作入口：**iOS 包改动**看 16.2 的 SOP A/B/C/D；**服务端要配合什么**看 16.4；**为什么要这样改**看 16.3/16.5/16.6/16.7；**批量数据**看 16.8。
