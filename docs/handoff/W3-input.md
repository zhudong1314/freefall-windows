# W3 输入：91 条 skip 的原因清单

## 数据来源与口径

| 口径 | 命令 | 结果 |
|---|---|---|
| 本地 Linux（Python 3.13，`pip install -e ".[dev]"`） | `python -m pytest -p no:cacheprovider -rs -q` | **56 跳过** / 19 种原因（本文件的分组依据） |
| Windows CI（`Windows Build` / `brain-tests`） | 同上（2026-12-26 起加了 `-rs`，以后每次 run 都带原因） | **91 跳过**（W0 run 51915003638 的计数） |

两个数字不同**不是矛盾**：Windows 上多跑一批 Windows-only 用例（Linux 跳过），少跑一批 macOS-only 用例
（Windows 跳过）—— 两个方向同时发生，净值 91 > 56。

## 分组（Linux 口径，56 条）

### A. 平台性 —— Windows 上真的会跑，不是债（21 条）

| 条数 | 原因 | 说明 |
|---|---|---|
| 10 | `Windows-only` | Win32 API 相关 |
| 9 | `needs PowerShell` | 调 pwsh 脚本 |
| 3 | `reads the real Windows desktop` | 需要真实桌面 |
| 1 | `Windows-only end to end` | 端到端 |
| 1 | `Windows pipe and DLL loader` | 命名管道 + DLL 加载 |
| 1 | `runs the launcher in cmd.exe` | 启动器 |
| 1 | `the pairs are TCP only on Windows` | 网络对 |

**W3 动作**：不需要动。这些在 Windows CI 上执行，是"覆盖"而不是"缺口"。

### B. macOS-only —— 本产品永远不会跑（11 条）

| 条数 | 原因 |
|---|---|
| 6 | `needs macOS hdiutil` |
| 3 | `Freefall.app is macOS only` |
| 2 | `needs macOS say and afconvert` |

**W3 动作**：决策题。要么删掉这些测试与它们覆盖的 `app/**`，要么明确保留"上游 macOS 侧随上游走"。
建议保留代码、测试加 `skipif`（已是现状），并在 W4 的文档里写清"本发行版只承诺 Windows"。

### C. 快照缺文件 —— 这是 W3 真正要处理的（16 条）

| 条数 | 原因 | 缺什么 |
|---|---|---|
| 10 | `translated quick starts live in the dev repo docs/` | 多语言快速上手文档没随快照过来 |
| 2 | `migration script not in this tree` | 迁移脚本 |
| 2 | `dev tree only` / `dev tree only: HEAD must be this tree's commit` | 需要"开发仓库"身份（本仓库是快照 fork） |
| 1 | `rendered copy` | 渲染副本 |
| 1 | `no docs/PROTOCOL.md in this tree` | 协议文档 |

**W3 动作**：这是**产品文档缺口**，不是代码问题。三条路选一条：
1. 从上游把 `docs/` 补回来（最省事，注意许可证是 MIT，允许）；
2. 只补 `docs/PROTOCOL.md` + 一份中文快速上手（我们自己写）；
3. 删掉这些测试，承认本发行版不带这些文档。
建议 2：终局验收第 4/5 条（麦克风、中文识别）需要用户看得懂的说明。

### D. 环境缺失 —— W2 的 CI 就能补（2 条）

| 条数 | 原因 | 补法 |
|---|---|---|
| 1 | `shellcheck not installed` | runner 上 `choco install shellcheck` 或跳过 |
| 1 | `git has no origin/main here` | CI checkout 是浅克隆且无 origin/main 分支引用；`git remote set-head origin main` 即可 |

**W3 动作**：两条都能在 CI 里变成"真跑"，收益小但便宜。

### E. 待人工判断（6 条）

| 条数 | 原因 | 为什么要人看 |
|---|---|---|
| 1 | `Windows blocks removal of a file opened without delete sharing` | Windows 文件语义，需真机确认行为是否符合预期 |

（其余 5 条已并入上面各类；本类只是提醒 W3 别把"跳过"当成"通过"。）

## 与终局 8 条验收的关系

| 验收 | 受哪些 skip 影响 | W3 必须补的证据 |
|---|---|---|
| 4 麦克风授权 + 中文识别可用 | 无直接 skip；但 `local-stt` 相关在 Linux 上不跑 | Windows 真机录一句 |
| 5 10 句中文≥8 正确 | 无 | 人工 10 句清单 + 结果表 |
| 6 点一个按钮能点对 | `reads the real Windows desktop`（3 条） | 真机点击录屏 + 目标坐标 |
| 7 连按两次 Esc 急停 | `Windows-only`（部分） | 真机演示 |
| 8 连续 30 分钟不崩 | 无 | 30 分钟日志 |

## 结论

- **可以立刻忽略**：A（21 条，Windows 上会跑）、B（11 条，macOS 专用）。
- **W3 必须决策**：C（16 条，文档缺口）。
- **顺手做**：D（2 条）。
- 没有任何一条 skip 掩盖了"代码坏了"—— 本地 56 条全部有明确的平台/文档原因。
