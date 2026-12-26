# PROGRESS — Windows 稳定版

> 本文件是跨窗口的唯一续传依据。每完成一步就更新，不靠对话记忆。
> 细节在 `docs/handoff/`：`W1.md`（同步审计）、`W2.md`（打包审计）、`W3-input.md`（146 条 skip 的成因）。

## 当前阶段

**W2 — 打包与产物：完成**（分支 `w1-sync`，commit `54ce2f5`，CI 三 job 全绿）
**下一个窗口：W3 — 真机验收 + 语音链路证据**

交付物已发布：<https://github.com/zhudong1314/freefall-windows/releases/tag/w2-0.3.1>（预发布，未签名）

## 历史（已完成窗口）

| 窗口 | 结果 | 关键产物 |
|---|---|---|
| W0 立项与地基 | ✅ 完成 | `w0-setup` 分支、4 个状态文件、`windows-build.yml`、CI run 51915003638 绿 |
| W1 同步到 base 0.3.1 | ✅ 完成（条件通过） | 三方合并 0.2.0→0.3.1；`cargo check`/全 workspace 零错误；锁文件 47 pin |

W1 明细与 8 文件理由见 `docs/handoff/W1.md`。

## 上次通过的检查（W2，全部有 run id）

| 检查 | 结果 | 证据 |
|---|---|---|
| Windows `cargo test -p freefall-windows` | ✅ 124 passed | run **51928138017** / `rust-tests` |
| 全 workspace `cargo check --all-targets` | ✅ | 同上 |
| Tauri 界面层 `cargo check -p freefall-desktop` | ✅ 2m37s | 同上（`Checking freefall-windows v0.3.1`） |
| Windows pytest | ✅ **9075 passed / 146 skipped / 0 failed**（15m48s） | run **51928138017** / `brain-tests` |
| `cargo tauri build` | ✅ 产出 60.99 MiB NSIS | run 51928138017 / `build` |
| 产物组装 | ✅ setup exe 61.0 MB + portable zip 94.5 MB + SHA256SUMS | 同上 |
| 30 秒冒烟 | ✅ `alive=True`，**stderr 为空**，写出 `%APPDATA%\com.freefall.windows\brain.toml`(459B) | 同上 |
| 哈希本地复核 | ✅ `sha256sum -c SHA256SUMS` → 两项 OK | 下载 artifact 后本地核对 |
| 锁文件与 pyproject 一致 | ✅ 47 精确 pin，`check-lock --target windows` 通过 | 本地 `dmg_brain.py` |
| `model_space` 修复 | ✅ 5 个坐标相关测试文件全绿 | 本地 + CI |

## CI 记录

- workflow `Windows Build`，`workflow_dispatch` 手动触发，输入 `scope` / `build_exe`
- **run 51928138017（`54ce2f5`，`scope=all`）→ 全绿**：三个 job 全部 success，产物已发预发布
- run 51926030271（`a0c2a8f`）：brain-tests ✅、rust-tests ✅、build ✗（死在"组装"步骤，见下）
- run 51923678011（`b7f8660`）：rust-tests ✅（首次证明 Tauri crate 在 Windows 可编译）
- run 51923146011（`7011895`）：Tauri check 首跑，被并发取消

## 本窗口修掉的三个真问题

1. **打包链路选错**：W0 的 build job 走 base 的 MSI（打出来是命令行代理，无托盘/浮层）。已改为 Tauri 链路。
2. **`model_space()` 不认 Windows 路径**：LocModel 用 `C:\...\Qwen3.6-27B-Q4_K_M.gguf` 作模型名，
   被判成像素坐标 → 点击会偏（正打在第 6 条验收上）。W1 判断"界面层这处改动已被 base 覆盖"是错的。
3. **锁文件缺环境标记**：合并的 11 个语音包漏了 `; python_version >= '3.12' and < '3.14'`，
   `check-lock` 会拒（CI 第 20 分钟才炸）。已用 `dmg_brain.write_lock(target='windows')` 重生成。

附带一处：build job 按 `Freefall.exe` 找产物失败 —— 二进制实际叫 `freefall-desktop.exe`（productName 只命名包）。

## 未解决问题（按重要性）

1. **托盘/浮层/麦克风/中文识别/点击/Esc/30 分钟均未经真机验证**。CI 无桌面，只能证明进程活着。
   → 需用户在 Windows 上跑第 1–8 条验收。
2. **语音链路在 CI 里没跑**：CI 只装 `.[dev]`，`local-stt`（onnx-asr/numpy…）未装，有一条测试正是
   `could not import 'numpy'` 跳过。**中文识别目前零自动化证据**。
3. **Windows 供应链缺口**：密钥目录的 POSIX 权限检查在 Windows 被跳过（3 条测试），ACL 等价检查未补；
   `os.getuid` 让"ChatGPT 套餐"provider 在 Windows 不能跑（4 条测试，上游 issue #63）。
4. **Codex 在 Windows 无受信任实现**（14 条测试跳过）。MVP 若不需要，写进"不支持项"。
5. **exe 未签名**：SmartScreen 会拦一次；签名不在 W0–W3 范围。
6. **中文语音模型**：现有 `local_speech.py` 内置 `parakeet:v3` / `canary:180m-flash` 不含中文，
   任务书要求的 SenseVoice + sherpa-onnx 属于**补能力**，不是换运行时。
7. `build-msi.ps1 -Version` 默认值仍是旧的（不参与交付，无影响）。
8. 146 条 skip 的分类与处置建议见 `docs/handoff/W3-input.md`。

## 下一步第一件事（W3）

1. 用户下载 <https://github.com/zhudong1314/freefall-windows/releases/tag/w2-0.3.1>，
   先验第 1/2/3 条（安装不报错、便携解压即用、托盘+浮层出现），把 `%APPDATA%\com.freefall.windows\` 回传。
2. 我这边并行：给 CI 装 `local-stt` 让语音链路跑起来；补密钥目录的 Windows ACL 检查；
   决定 ChatGPT 套餐 provider 在 Windows 上是"置灰"还是"修通"。

## 关键决策

| # | 决策 | 理由 |
|---|---|---|
| D1 | 只在 CI（windows-latest）构建，本地 Linux 只做静态检查与 pytest | 本机无 Windows |
| D2 | **打包只走 Tauri 链路**（`build.cmd` → `cargo tauri build`） | 产品是托盘应用；MSI 链路打的是命令行代理 |
| D3 | 便携 zip 取 Tauri 产物（`freefall-desktop.exe` + `brain\` + README），不是 MSI 的 stage 树 | 便携版必须与安装版是同一个程序 |
| D4 | 冒烟 = 启动打包好的 exe，30 秒存活 + 收集 stderr 与数据目录 | 托盘应用没有 `--fake`；进程存活+写出配置才是可观测信号 |
| D5 | CI 里的 action 一律按 commit SHA 钉死 | 商用供应链要求 |
| D6 | 不改 `build.ps1` 设的 `CARGO_TARGET_DIR=C:\ff-target` | 短路径防 LNK1104；让 CI 去适配它，而不是反过来 |
| D7 | `main` 与工作分支同一提交 | GitHub 只注册默认分支上的 workflow |
| D8 | workflow 纯 ASCII | `gate.py` 无编码参数读 workflow，Windows 默认 cp1252 |
| D9 | 交付通道用**预发布 Release**（`w2-0.3.1`），不只靠 artifact | artifact 14 天过期且需登录；Release 给用户一个可点的链接 |
| D10 | 版本号统一 0.3.1（`pyproject` / `tauri.conf.json` / `src-tauri/Cargo.toml`） | 产物名与关于框一致 |
