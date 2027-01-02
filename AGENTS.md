# AGENTS.md — 本仓库的执行须知

fork of `lingdujieshuo/freefall-windows`（MIT）。上游大脑仓库：`walidboulanouar/freefall`（MIT）。
Windows 代理 + Tauri 桌面界面 + Python 大脑，全部集在一个仓库里。

**仓库关系（别误判成真 fork）**：`lingdujieshuo/freefall-windows` = `freefall` **0.2.0 快照 + 自有 Tauri 层**，
与 `walidboulanouar/freefall` **无共同祖先**（`git merge-base` 为空，基线提交 `4ddb9ab`）。
所以同步上游**不能用 `git merge`**，要用三方 apply：见 `docs/handoff/W1.md`。
W1 之后本仓库的 Rust/Python 主体 = base **0.3.1**（`a85dec9`），界面层增量已回填。

## 0. 跨窗口续传（开工必读 / 收工必写）

**开工前按顺序读这 5 份，不要重新调试已记录的问题**：
1. `AGENTS.md`（本文件）
2. `PROGRESS.md`（人读的进度、证据、下一步第一件事）
3. `state.json`（机读：artifacts / open_issues / next_step / 历史 CI run）
4. `docs/handoff/` 最新一篇（W1.md / W2.md / W3.md）
5. 当前分支最新提交（工作分支 `w1-merge-base`，`main` 只用于注册 workflow）

**收工前必须回写**（否则下个窗口只能重来）：
- 真机反馈、CI run 编号、关键决策、新发现的坑 → 同时写进 `PROGRESS.md` 和 `state.json`（`artifacts` 追加、`open_issues` 增删、更新 `next_step`）。
- 只写结论和可复现证据（run id、提交号、日志路径、文件路径），不写对话过程。
- 内部清单放仓库根目录，不放 `docs/`（`docs/` 是 GitHub Pages 站点根）。
- 提交信息里写清「做了什么 / 证据 / 下一步」。

## 1. 环境事实

- 开发容器是 **Linux，没有 Windows**：不能构建、不能运行、不能测试任何 Windows 产物。
- Windows 构建与测试 **只在 GitHub Actions `windows-latest` 上跑**，手动触发（Actions → Run workflow）。
- 最终验收由用户在 Windows 10/11 实机完成。

## 2. 构建与测试命令

| 目的 | 命令 | 说明 |
|---|---|---|
| 打 NSIS 安装包 exe（托盘应用） | `.\build.cmd`（= `clients\windows-app\scripts\build.ps1`） | 需 VS2022「C++ 桌面开发」、Python 3.13、Rust MSVC、WebView2；`tauri-cli` 缺则由脚本自行 `cargo install` |
| 打 MSI | `pwsh clients/windows/packaging/build-msi.ps1 -HostPython python` | WiX 5.0.2；内置 python.org **embeddable 3.13.17**，构建时校验其 SHA-256；产物 `clients/windows/packaging/out/Freefall-<ver>-x64.msi` |
| 只装大脑依赖 | `python -m pip install -e ".[dev]"` | `dev` = pytest 9.2.0 等；`local-stt` 是另一个 extra |
| Python 测试 | `python -m pytest -p no:cacheprovider` | 仓库根的 `ci.yml` 在 Windows 上跳过少数平台不适用用例（见 `tests/conftest.py`） |
| Rust 测试 | `cargo test --locked --manifest-path clients/Cargo.toml` | **cargo 工作区根在 `clients/`，不在仓库根** |
| 客户端 lint | `cargo clippy --locked --manifest-path clients/Cargo.toml --workspace --all-targets -- -D warnings` | 警告即错误 |
| 冒烟握手 | `bin\freefall-windows.exe --fake` | 只连脑子、不装输入钩子、不抓屏；脑子应答则退出 0 |

## 3. CI

| workflow | 触发 | 用途 |
|---|---|---|
| `CI`（`ci.yml`） | `workflow_dispatch` | 合并门：`lint`、`schema`、`python-{macos,ubuntu,windows}`、`rust-{macos,ubuntu,windows}`、`linux-e2e`、`swift`、`install`、`gitleaks`、`audit`、`workflows`、`leak-scan`、`msi` |
| `Release`（`release.yml`） | `workflow_dispatch`（原本 `v*` tag） | 出 DMG / AppImage / MSI + `SHA256SUMS`，只生成 draft |
| `CodeQL` / `Scorecard` | 计划任务 | 供应链扫描 |
| **`Windows Build`（`windows-build.yml`）** | `workflow_dispatch` | W0 新增：`brain-tests`、`rust-tests`、`build`（MSI + 便携 zip + `SHA256SUMS` + 30 秒冒烟） |

固定参数：`RUST_TOOLCHAIN = 1.98.1`，MSI 用 Python 3.13，`actions/*` 一律按 commit SHA 钉死。

## 4. 产物路径

**产品是托盘应用**，走 Tauri 链路（`build.cmd` → `clients/windows-app/scripts/build.ps1`）。
base 的 MSI 链路（`clients/windows/packaging/build-msi.ps1`）打的是命令行代理，不是本产品，W2 起不再用。

| 产物 | 路径 |
|---|---|
| **安装包（产品）** | CI `dist/Freefall-Windows-0.3.1-setup.exe`（源：`C:\ff-target\release\bundle\nsis\Freefall_<ver>_x64-setup.exe`） |
| **便携 zip（产品）** | CI `dist/Freefall-Windows-0.3.1-portable.zip`（`freefall-desktop.exe` + `brain\` + `README.txt`） |
| 应用二进制 | `C:\ff-target\release\freefall-desktop.exe`（**不是** `Freefall.exe`：productName 只命名 bundle） |
| 校验和 | CI `dist/SHA256SUMS` |
| （旧）MSI | `clients/windows/packaging/out/Freefall-<ver>-x64.msi` —— 只作参考，不是交付物 |

## 5. 已知坑（踩过，别再踩）

1. **`freefall-windows` 没有 `[lib]`**，只有 `[[bin]]`（`freefall-windows`、`freefall-fixture`）。
   `cargo test -p freefall-windows --lib` 会报 "no library targets found"。用 `--manifest-path clients/Cargo.toml -p freefall-windows`。
2. **cargo 工作区不在仓库根**：根目录没有 `Cargo.toml`，直接 `cargo test` 会失败。
3. **`CARGO_TARGET_DIR` 分两条链路看**：`build-msi.ps1` 硬编码 `clients\target\release\freefall-windows.exe`，
   改了就断；而 `clients/windows-app/scripts/build.ps1` **自己**把 `CARGO_TARGET_DIR` 设成 `C:\ff-target`（短路径防 LNK1104），
   所以 Tauri 的产物在 `C:\ff-target\release\...`，不在 `src-tauri\target`。CI 里别去 `src-tauri/target` 找 exe。
4. **版本号**：W1 之后统一到 `0.3.1`（`pyproject.toml` / `tauri.conf.json` / `src-tauri/Cargo.toml`）。
   `build-msi.ps1 -Version` 仍是旧默认值；CI 里用通配抓文件，不要硬编码版本。
5. **模型不是构建期下载**：构建期只下载并校验 embeddable Python 的 SHA-256。
   ASR 模型由用户运行时经 `freefall speech-model download` 拉取（每个文件钉了 SHA-256，见 `local_speech.py` 的 `MODELS`）。
   所以「模型目录缓存」对 CI 无用，要缓存的是 `~/.cargo`、`clients/target`、pip。
6. **`docs/` 是 GitHub Pages 站点根**（`index.html`、`404.html`、`sitemap.xml` 等）。
   `docs/PLAN.md` 放在这里；若仓库 Pages 从 `/docs` 发布，它会变成公开页面，注意别写内部信息。
7. **YAML 校验**：PyYAML 会把顶层键 `on` 解析成 `True`，看到 `True:` 不是错误。
8. 产物**未签名**：Windows Smart App Control 会按「声誉」判断未签名 exe，可能拦截。签名不在 W0–W2 范围。
9. 首次构建慢（拉 embeddable Python + 哈希锁 wheels + `tauri-cli` 编译）。
10. **workflow 文件必须是纯 ASCII**：`scripts/ci/gate.py:132` 用 `path.read_text()` 无编码参数读 `.github/workflows/*.yml`，Windows 默认 cp1252，中文注释会让 `test_ci_gate.py` 抛 `UnicodeDecodeError`（Linux 上是 UTF-8，所以本地不复现）。改 workflow 后请用 `LC_ALL=C PYTHONUTF8=0 pytest tests/test_ci_gate.py` 自测。Markdown 文档不受影响。
11. **`scripts/brain-lock-windows.txt` 必须用生成器产出，不能手改**：`build-brain.ps1` 会跑
    `python scripts/dmg_brain.py check-lock --target windows`，它**比对环境标记**（`python_version >= '3.12' and < '3.14'`
    等）。三方合并只搬 `name==version` 与 hash 会漏标记，CI 到第 20 分钟才炸。正确做法：
    `python -c "import sys;sys.path.insert(0,'scripts');import dmg_brain;dmg_brain.write_lock(target='windows')"`（需要 `uv`）。
12. **应用二进制叫 `freefall-desktop.exe`**：`productName: "Freefall"` 只命名 bundle 与快捷方式。便携版就用这个文件名，
    不要改名（单实例/资源路径都依赖 exe 位置而非名字，但改名没有收益只有风险）。
13. **Windows CI 的基线数字**（`a0c2a8f`，`brain-tests`）：`9075 passed, 146 skipped, 0 failed`，约 16 分钟。
    跳过原因清单见 `docs/handoff/W3-input.md`；其中"`could not import 'numpy'`"意味着**语音链路在 CI 里没跑**。

## 6. 许可证约束（商用红线）

- 允许：MIT、Apache-2.0（`sherpa-onnx`、SenseVoice 即 Apache-2.0）。
- **禁止**：`starixs/StarDive` 及任何 PolyForm / 非商用 / 未知许可代码。不要复制、不要 `git submodule`、不要「参考实现再改写」。
- 不改 `LICENSE`、不删版权头、不加限制商用条款。
- 新增依赖前先确认 SPDX 落在宽松清单内，否则换成等价宽松库。

## 7. 本仓库的三条硬规矩

1. 界面层不重写，底座不替换。
2. 说「通过」必须有 CI run id 或测试输出。
3. 用户只在两件事上被请求：Fork、实机验机。其他一律代理自己干完。
