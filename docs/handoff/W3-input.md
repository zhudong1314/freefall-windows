# W3 输入：跳过用例的原因清单

## 口径

| 口径 | 命令 | 结果 |
|---|---|---|
| **Windows CI（产品口径）** | `python -m pytest -p no:cacheprovider -rs`（run 51926030271 / `brain-tests`） | **9075 passed / 146 skipped / 0 failed** |
| 本地 Linux（对照） | 同上 | 56 skipped / 0 failed（1 条 IPv6 用例因容器无 `::1` 而失败，非代码问题） |

下表按 **Windows CI** 分组：日志里 88 条 `SKIPPED` 行合计覆盖 124 个用例，其余 22 个来自 pytest 汇总行
（原因行格式不一），因此"分组条数"总和略小于 146。

Windows 上跳过的原因几乎全是"macOS/Linux 专用"，而不是"Windows 没实现" —— 这对我们是好消息。

## A. 平台性：Windows 上本来就不该跑（约 78 条）

| 条数 | 原因 | 说明 |
|---|---|---|
| 21 | `AppRun is a POSIX shell script` | AppImage 打包产物 |
| 9 | `POSIX launcher` | Linux 启动器 |
| 8 | `the AppImage launcher runs on Linux` | 同上 |
| 8 | `shell-script fakes and POSIX ownership checks` | 用 shell 脚本伪造的依赖 |
| 7 | `pseudo-terminals are POSIX` | pty |
| 6 | `needs macOS hdiutil` | DMG |
| 3 | `Freefall.app is macOS only` | macOS app bundle |
| 3 | `no character devices or FIFOs` | POSIX 设备 |
| 3 | `needs a bash that runs scripts` | bash 脚本 |
| 2 | `the brain's control socket is POSIX; Windows uses a file` | 已有 Windows 实现，另一条路 |
| 2 | `POSIX FIFOs` / 2 `POSIX mode bits` / 1 `POSIX permission bits` | 权限模型 |
| 2 | `unix sockets` / 1 `no Unix socket pairs here` | |
| 2 | `needs macOS say and afconvert` | TTS |
| 1 | `macOS and Linux only` / 1 `the Mac prompt` | |

**W3 动作**：无。这些是"上游 macOS/Linux 侧随上游走"的测试，保留 skip 即可，不删代码。

## B. Windows 功能缺口：这是真问题，必须决策（23 条）

| 条数 | 原因 | 影响 |
|---|---|---|
| **14** | `no Codex is trusted on Windows yet` | Codex 执行端在 Windows 上没有受信任实现 |
| **4** | `Windows: the ChatGPT plan provider calls os.getuid, so it cannot run on Windows (issue #63)` | **用户选"ChatGPT 套餐"登录时在 Windows 上跑不起来** |
| 3 | `Windows: checks POSIX file modes (0700 folders, 0600 files); Windows uses ACLs (issue #63)` | 凭据目录权限检查在 Windows 上被跳过 → 密钥文件权限没有等价校验 |
| 2 | `Windows: hard-codes /tmp, which Windows does not have (issue #63)` | 临时目录 |

**W3 动作（建议）**：

1. **ChatGPT 套餐登录**：先查产品是否把它当一等公民。若不是 → W4 文档明确"Windows 版请用 API Key 或本地模型"，
   并在设置界面把该选项在 Windows 上置灰（比"能点但报错"好）。
2. **密钥文件权限**：Windows 上用 ACL 替代 mode 检查（`icacls` / `GetNamedSecurityInfo`）。这属于供应链红线：
   凭据目录必须只有当前用户可读。建议 W3 就补。
3. **Codex**：确认 MVP 不需要，写进 W4 的"不支持项"。
4. `/tmp` → `tempfile.gettempdir()`，小改动，顺手修。

## C. 快照内容缺口：文档没跟着过来（16 条）

| 条数 | 原因 | 缺什么 |
|---|---|---|
| 10 | `translated quick starts live in the dev repo docs/` | 多语言快速上手 |
| 2 | `migration script not in this tree` | 迁移脚本 |
| 2 | `dev tree only` / `dev tree only: HEAD must be this tree's commit` | 需要"开发仓库"身份 |
| 1 | `rendered copy` | 渲染副本 |
| 1 | `no docs/PROTOCOL.md in this tree` | 协议文档 |

**W3 动作**：产品文档缺口，不是代码问题。建议**自己写一份中文快速上手**（验收第 4/5 条用户会照着做），
其余接受缺失。不要为了 16 条测试去搬上游 `docs/`（体积大、且是 macOS 口径）。

## D. 环境缺失（3 条）

| 条数 | 原因 | 补法 |
|---|---|---|
| 1 | `could not import 'numpy': No module named 'numpy'` | CI 只装了 `.[dev]`，`local-stt` 额外依赖没装。**语音相关测试在 CI 里是"没跑"** |
| 1 | `shellcheck not installed` | runner 上装 shellcheck |
| 1 | `git has no origin/main here` | 浅克隆无 origin/main；`git remote set-head origin main` |

**W3 动作**：`numpy` 这条要特别注意 —— 中文识别是核心功能，但 CI 里 `local-stt` 没装，
所以**没有任何自动化证据证明语音链路可用**。W3 要么让 CI 装 `local-stt`，要么接受"只能真机验"。

## 与终局 8 条验收的关系

| 验收 | 自动化证据 | 缺口 |
|---|---|---|
| 1 安装不报错 | build job 的 setup exe | 需真机装一次 |
| 2 便携解压即用 | 便携 zip + 30 秒冒烟 | 需真机解压跑 |
| 3 托盘+浮层出现 | 冒烟只能证明"进程活着" | **需真机看界面** |
| 4 麦克风授权 | 无 | 需真机 |
| 5 中文识别≥8/10 | **CI 里被 skip（无 numpy）** | 需真机 + CI 补依赖 |
| 6 点按钮能点对 | `test_coordinates` / `test_locmodel_vendor`（已修 Windows 路径 bug） | 需真机点击 |
| 7 双击 Esc 急停 | 部分覆盖 | 需真机 |
| 8 30 分钟不崩 | 30 秒冒烟 | 需真机 30 分钟 |

## 结论

- **A（78 条）可以永远忽略**；
- **B（23 条）只有 ChatGPT 套餐与密钥 ACL 两条值得在 W3 动手**；
- **C（16 条）是文档缺口**，建议自己写中文快速上手；
- **D 的 numpy** 意味着"语音链路没有 CI 证据" —— W4 验收表里必须写成"仅真机可验"。
