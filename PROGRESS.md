# PROGRESS — Windows 稳定版

> 本文件是跨窗口的唯一续传依据。每完成一步就更新，不靠对话记忆。

## 当前阶段

**W0 — 立项与地基**（分支 `w0-setup`）

## 上次通过的检查

| 检查 | 结果 | 证据 |
|---|---|---|
| 账号与 token 有效 | ✅ | `GET /user` → `zhudong1314` (id 257050269) |
| `lingdujieshuo/freefall-windows` 存在、MIT、默认分支 main | ✅ | GitHub API：278★、`spdx_id: MIT`、`pushed_at 2026-12-23` |
| `walidboulanouar/freefall` 存在、MIT、默认分支 main | ✅ | GitHub API：43,829★、`spdx_id: MIT`、`pushed_at 2026-12-25` |
| 主干核心 API 在 base 仓库确实存在 | ✅ | `clients/windows/src/brain.rs:70 StartedBrain`、`clients/core` 的 `InputArbiter::new`、`clients/protocol/src/lib.rs:131 Mode::parse`、`clients/windows/src/win/mod.rs:55 backends()` |
| 4 个状态文件 + `windows-build.yml` 已写 | ✅ | 本地 `w0-setup` 分支已提交在 `upstream/main` `7812d2a` 之上（与 fork 的 main 同史），等 fork 后推送 |
| workflow YAML 合法 | ✅ | `yaml.safe_load` 通过（顶层 `on` 被解析成 `True`，正常）；`actionlint 1.7.7` 零告警 |
| workflow 里 5 段 PowerShell 语法合法 | ✅ | PowerShell 7.4.6 `Parser::ParseFile` 逐段解析，5/5 OK |
| 便携 zip + `SHA256SUMS` 逻辑实测 | ✅ | 用假 stage 树本地跑通：zip 顶层带 `Freefall-0.2.0/` 目录，`sha256sum -c` 两项 OK |
| 本地仓库预置 | ✅ | `/workspace/project`：远端 `origin`(fork) / `upstream` / `base` 已加，`w0-setup` 已在 `7812d2a` 之上提交 |

## 未解决问题

1. **阻塞（需用户操作）**：`zhudong1314/freefall-windows` fork 不存在（`GET /repos/...` → 404，账号下仅 `codex-zh-i18n`）。
   - 做法：打开 <https://github.com/lingdujieshuo/freefall-windows> → 右上 **Fork** → Owner 选 `zhudong1314` → **Create fork**。
   - 成功标志：打开 <https://github.com/zhudong1314/freefall-windows> 能看到仓库，标题下有 `forked from lingdujieshuo/freefall-windows`。
2. **中文语音栈与任务书不一致**：仓库现有 `src/freefall/audio/local_speech.py` 用 `onnx-asr` + `onnxruntime`，内置模型为 `parakeet:v3`（多语但**不含中文**）与 `canary:180m-flash`（英/法/德/西）。任务书要求中文用 **SenseVoice + sherpa-onnx**（Apache-2.0）。→ 这不是换运行时，是补能力。W3 处理，W1 不动。
3. **版本号三处不一致**：`clients/windows-app/src-tauri/tauri.conf.json` = 0.2.8，`pyproject.toml` = 0.2.0，`build-msi.ps1` 默认 `-Version 0.2.0`。W2 打包前必须定一个发布版本号。
4. 任务书的 `cargo test -p freefall-windows --lib` 在本仓库**无法成立**：该 crate 只有 `[[bin]]`、无 `[lib]`（`clients/windows/Cargo.toml`）。已改为 `--manifest-path clients/Cargo.toml -p freefall-windows`；且 cargo 工作区根在 `clients/`，不在仓库根。

## 下一步第一件事（W1）

把 `base`（walidboulanouar/freefall）主干合进本仓库，冲突修到：

```bash
cargo check --manifest-path clients/Cargo.toml -p freefall-windows --target x86_64-pc-windows-msvc
```

## 关键决策

| # | 决策 | 理由 |
|---|---|---|
| D1 | 只在 CI（windows-latest）构建，本地 Linux 容器不构建 Windows 程序 | 本机无 Windows；`workflow_dispatch` 手动触发，成本可控 |
| D2 | 打包保留仓库原有两条路：`build-msi.ps1` → MSI；`build.cmd` → Tauri NSIS exe | 不重写界面层、不新造打包器 |
| D3 | 便携版 zip 由 CI 从 MSI 的 `out/stage` 目录直接压缩，不另写脚本 | stage 树本身就是完整可运行目录（`bin/` + `brain/` + 启动器 + `LICENSE.txt`） |
| D4 | 冒烟测试用仓库自带的 `freefall-windows.exe --fake` 握手，而非「进程存活 30 秒」 | `--fake` 不装输入钩子、不抓屏，仅在脑子应答时退出 0，是真信号；进程存活是假信号 |
| D5 | CI 里的 action 一律按 commit SHA 钉死 | 与仓库既有 `ci.yml` / `release.yml` 一致，商用供应链要求 |
| D6 | 不设 `CARGO_TARGET_DIR` | `build-msi.ps1` 硬编码 `clients\target\release`，改了会断 |

## CI 记录

- workflow：`Windows Build`（`.github/workflows/windows-build.yml`）
- 最近一次手动运行：**尚未触发**（`w0-setup` 未推送：fork 不存在）
