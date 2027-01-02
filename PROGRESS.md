# PROGRESS — Windows 稳定版

> 本文件是跨窗口的唯一续传依据。每完成一步就更新，不靠对话记忆。
> 细节在 `docs/handoff/`：`W1.md`（同步审计）、`W2.md`（打包审计）、`W3-input.md`（146 条 skip 的成因）。

## W1 合并 base 0.6.0（分支 `w1-merge-base`，✅ 已完成，CI 绿）

| 项 | 状态 | 证据 |
|---|---|---|
| 9 个文件 23 处冲突手工裁决 | ✅ | 并集 12 / 嵌合 7 / 让位 4；全仓 `grep` 无 `<<<<<<<` 带头标记 |
| Python 语法 | ✅ | `python -m compileall -q src tests scripts` |
| `cargo check -p freefall-windows` | ✅ | 本地通过（首次 8m08s） |
| 全 workspace `-D warnings --all-targets` | ✅ | 本地通过；补 `clients/core/src/runner.rs` 两处测试字面量缺 `error_code` |
| Python 相关测试子集（done/blocked/off_target/canary/cli/client/protocol/providers/server/windows_*） | ✅ ~150 条 | 本地 `pytest` |
| 版本号 0.6.0 统一 | ✅ | `pyproject.toml`、`tauri.conf.json`、`src-tauri/Cargo.toml`(+`Cargo.lock`)、`build-msi.ps1 -Version` |
| 提交与推送 | ✅ | `6c0edea` → `origin/w1-merge-base` |
| CI 绿色 run | ✅ | run **53172190319**（`f205ecc`，`tests-only`）：`brain-tests` **17812 passed / 244 skipped / 0 failed**（44m24s，上限已由 40 提到 75 分钟）；`rust-tests` success |

裁决要点：
- `loop.py` done 验证：保住上游 0.6.0 新流程，把自有 `stale → threshold = max(done_threshold, 0.8)` 嵌进 `low` 计算；上游更严的「第二次无变化 done 直接 `no_effect`」优先；`tests/test_done_verification.py` 两条同步改为 0.6.0 语义。
- `local_speech.py` / `test_canary_language.py`：Whisper 语言提示让位上游 `hint_languages`（覆盖 `zh-CN→zh`、粤语、未知码回落），删掉被覆盖的旧分支与旧用例。
- 其余：并集常数/属性/方法/导入；`cli.py` 的 Windows 非阻塞管道读取复用上游 `pipe_fd`/`read`；`dispatch.py` 的 `error_code` 与 `refusal_detail` 并存；`Disclosure.swift` 两处 = `isSelfHosted` 范围 + 上游 `localModelRecipient`。
- 内部清单：根目录 `W1-SEAMS.md`（接缝）、`W1-REDUNDANCY.md`（可删/重复/让位留档），不入库。

首跑 run 53165284968（`6c0edea`）`brain-tests` 7 failed 并在 88% 被 40 分钟上限掐断，已在 `f205ecc` 修复：
- 让位上游（5 条）：删掉自有 `SessionBrain.off_target()` 覆写。0.6.0 的 `keys_elsewhere` 已在 Drive 且客户端报送 `frontmost_app` 时做同类检查（等新报告、按 stale_target 拒绝、提示前台 app 名），且明确 Background 按键直投目标进程不拦；自有的粗比对会在 Background 误拒（`test_issue_2595…`、`test_return_after_type_in_search_field` 四条）。通用 `Brain.off_target` 钩子 + `tests/test_off_target.py` 机制测试保留，第 5 条改为断言让位。
- Windows ChatGPT 计划（1 条）：上游 0.6.0 用 `winacl` 实现了 Windows 文件安全描述符所有者检查（public #282），旧“Windows 永远拒绝、ownership checks are unavailable”前提作废；`tests/test_chatgpt_windows.py` 改为按 `winacl.current_user()` 断言新语义，设置页 vendor 表仍无 chatgpt。
- 本地服务探测（1 条）：上游新测试不知道本仓库多出 `locmodel`（默认 `127.0.0.1:8686`）；`tests/test_doctor_local_servers.py` 的 loopback 计数 2 → 3 并补清 `FREEFALL_LOCMODEL_BASE_URL`。
- 超时：整套 Python 测试在 Windows runner 需约 45 分钟，`brain-tests` `timeout-minutes` 40 → 75（`tests/test_ci_gate.py` 24 条自检通过）。

## W3 真机试用反馈（w3-0.6.0，2027-01-02，待处理）

用户已装 `w3-0.6.0`（含 SenseVoice 预发布）并做了初步试用。

| 反馈 | 用户原话/现象 | 真机证据（`%APPDATA%\com.freefall.windows\`） | 对应工作 |
|---|---|---|---|
| 托盘/进出正常 | 「它在托盘里面是可以有，就是能正常进入退出的」 | 安装、启动、退出正常 | ✅ 已确认 |
| 规划模型不太好 | 「它的语言模型并不是很好」 | `settings.json`：`vendor=openai-compatible`、`model=agnes-3.0-flash`、`base_url=https://api.agnes-ai.cn/v1`；运行 `s_c7f182…jsonl` 出现 `HTTP 429 … 免费用户的 API 速率限制` | W3-J 模型质量/服务商提示 |
| 本地离线模型用不了 | 「那些本地离线啊什么的，明明已经下载了，但是使用不了」 | `brain.toml`：`stt = "sensevoice:small"`；`~/.freefall/models/` 里 SenseVoice（243 MB）与 Whisper Small（250 MB）文件齐全；`runs/` 有 4 个 0 行日志（10:06、10:09，疑似按住说话未出任务）；首次 Drive 任务 `s_e91ce4…jsonl` 报 `ConnectError: All connection attempts failed (127.0.0.1)`（默认 LocModel 未运行）。真机实测：随包大脑 `speech-model status` 显示 `sensevoice:small ready`、`whisper:small ready`，`runtime_available=True`，用 `zh_open_type.wav` 真转写成功（"打开记事本"，24 kHz 路径同样通过）；本机没有安装/监听 LocModel、Ollama、LM Studio（8686/11434/1234/8000 均无）。**待用户确认「本地离线」指语音模型还是本地大模型，以及按住说话时浮层提示了什么** | W3-J 本地模型可用性/诊断 |
| 执行轮次太少 | 「只能执行个几轮。这个我觉得可以让用户去自己决定执行多少轮，而不是一个默认的」 | 运行 `s_0056dd…jsonl`：`run_done.status="max_turns"`、`turns=6`（后台模式默认 `DEFAULT_MAX_TURNS=6`，接管 10；只有配置文件 / `FREEFALL_MAX_TURNS` / `--max-turns` 可改，Windows 设置页没有入口） | W3-K 设置页暴露最大轮次（0=默认） |
| 确认太频繁 | 「确认那一步，我觉得没有必要去都确认，或者说可以给它设置不同的权限。有的权限就是不需要点确认，它就自动去执行，有的需要每一步的确认」 | 代码：接管/后台模式每次任务开始前都弹授权窗（`agent.rs`），选项只有「允许本次任务（关闭逐步确认）/ 逐步确认 / 取消」，没有持久设置 | W3-L 授权方式设置：每次询问 / 自动执行（仅高风险操作确认）/ 逐步确认 |

### 已实现（本地验证通过，待 CI）

- `02fa6a3`（已推送 `w1-merge-base`；其 CI run 53238865863 被同分支新 run 取消）：
  - 设置 → 安全 新增「任务授权方式」（`ask` 每次任务前询问 / `auto` 自动执行，仅高风险操作确认 / `stepwise` 逐步确认）与「最大执行轮次」（0 = 默认：后台 6 / 接管 10；写入 `brain.toml` 的 `max_turns`）。
  - 接管/后台模式按授权方式决定是否弹任务级授权窗；`ask` 保持原行为。
  - 大脑 stdout/stderr 持久化到 `<数据目录>\brain\brain.log`（仅当「在本机保存运行日志」开启）。
  - `AGENTS.md` 增加跨窗口续传规则（开工前读 5 份、收工前回写）；本真机反馈写入 `PROGRESS.md` / `state.json`。
- `2491d0a`（已推送 `w1-merge-base`，CI run **53239236129**，tests-only，✅ **全绿**：`brain-tests` success（约 47 分钟）、`rust-tests` success（cargo test 172 passed + workspace check + Tauri 层含灵动岛编译通过）；同时验证 `02fa6a3` + `2491d0a`）：
  - 设置 → 外观 新增「显示顶部灵动岛（任务状态胶囊）」开关（`island`，默认开）。
  - 新增顶部居中的状态胶囊窗口 `island`（Tauri 无边框透明、置顶、不抢焦点、主屏顶部居中；显示状态/步骤/任务标题、录音波形、停止按钮；由 `UiEvent` 驱动，`island.html/css/js`）。
  - 主面板语音错误按原因给出中文提示（没听到声音 / 模型未就绪 / 缺 Key / 设置无效 / 运行时加载失败），不再一律提示「语音识别还没配置好」。
  - 本地模型未启动（`127.0.0.1` ConnectError）与 HTTP 429 限流在任务结束时给出中文提示。
- 本地验证：
  - `cargo check --manifest-path clients/windows-app/src-tauri/Cargo.toml` 通过；
  - `cargo test --manifest-path clients/Cargo.toml -p freefall-windows` → **172 passed**；
  - `cargo test --manifest-path clients/windows-app/src-tauri/Cargo.toml --lib` → **22 passed**（含 `settings::tests::approval_and_turn_limit_round_trip`）；
  - `node --check` 通过（app.js / zh-TW.js / locale.js / island.js / overlay.js）；capabilities JSON 合法。
- 真机语音排查结论：随包大脑 `runtime_available=True`、`sensevoice:small ready`、`whisper:small ready`；用 `zh_open_type.wav` 走 16 kHz 与 24 kHz（含 `EarlyTranscriber` 提前转写路径）均转写成功。因此问题更可能在录音/权限/按住时长，或旧错误提示误导（一律说「语音识别还没配置好」）。已改为按原因提示并把大脑日志落盘，下次真机试用可定位。

**下一步第一件事**：
1. ✅ 新包已构建：run **53247443186**（`scope=all`，commit `048da67`）全绿（`brain-tests`、`speech-tests`、`rust-tests`、`build` 全 success，30 秒冒烟通过）。
   - 产物在 CI artifact `freefall-windows-21`（264 MB，`dist/`）：`Freefall-Windows-0.6.0-setup.exe`（sha256 `a90265d8…7306`）、`Freefall-Windows-0.6.0-portable.zip`（sha256 `db498565…3b4f`）、`SHA256SUMS`。
   - 尚未发 Release：本机从 GitHub 下载大文件约 55 KB/s，由用户自行下载 artifact 真机复测。
2. 用户真机复测：按住说话出中文字、顶部灵动岛、最大轮次、授权方式；若语音仍失败，读 `%APPDATA%\com.freefall.windows\brain\brain.log` 定位（No speech heard / 模型错误 / 权限）。
3. 再做 W3-G（中文 app 元素表与点击）、E、F、D 阶段 2，以及界面/架构整理。

## 当前阶段

**W3 — 地基与稳定性：进行中**（分支 `w1-sync`）

| W3 项 | 状态 | 证据 |
|---|---|---|
| A 语音链路必须真跑（不许 mock） | ✅ 代码 + CI 绿 | run **52051886855** / `speech-tests`：Windows 上真模型 `7 passed in 12.91s`，`runtime_available: True` |
| B done 前重新截图复核 | ✅ CI 绿 | run **52053490537**；`tests/test_done_verification.py` 6 条；`nochange_done_threshold=0.8`，#624 仍绿 |
| C 副作用防护（UIPI） | ✅ CI 绿（run 52053490537）+ 协议稳定码（本轮） | 协议加 `error_code`（Rust 或散文可改/可译，大脑只认码）；`BLOCKED_HINT`；`_blocked_at`（done 门槛 0.8）；重复即停 `BLOCKED_TWICE`；`done_nochange` 计数；`tests/test_blocked_input.py` 6 条 |
| D 前台第三方 app 切回 | 未做 | |
| E 语音覆盖联网权限 | 未做 | |
| F 设备清单/输出设备切换 | 未做 | |
| G 微信等中文 app 可操作性 | 未做 | |
| H 30 分钟稳定性 | 未做（需 W4 完后真机跑） | |
| D 目标不在前台（阶段 1） | ✅ 已被上游 0.6.0 接替（W1） | 原 `SessionBrain.off_target()` 覆写让位上游 `keys_elsewhere`（Drive 且客户端报 `frontmost_app` 时等新报告再拒，Background 直投目标进程不拦）；通用 `Brain.off_target` 钩子与 done 门槛 0.8 保留；`tests/test_off_target.py` 4 条机制测试 + 1 条让位断言 |
| I ChatGPT 套餐置灰 | ✅ 部分被上游 0.6.0 更新（W1） | 上游 `winacl` 已实现 Windows 文件安全描述符所有者检查（public #282），`ownership_issue()` 仅在读不到账户身份时拒绝；Windows 设置页 vendor 表仍不含 chatgpt；`tests/test_chatgpt_windows.py` 两处断言已按新语义更新 |
| 中文语音（SenseVoice，W3 补能力） | ✅ CI 绿 | run **53187719479**（`4a95775`，speech-only）：`speech-tests` 真模型 **11 passed**（whisper:small + sensevoice:small 各自钉哈希安装后真转写）+ 语音 4 文件 **146 passed**；run **53187746301**（同提交临时分支）：`rust-tests` success（Tauri `speech.rs` 模型表 + 设置页改动编译/单测通过）；选型结论见下节 |

W3-A 的实质：`test_voice_e2e.py` 用假 Whisper 服务器，从未证明真识别器能出字。新增 `tests/test_speech_real_model.py`：真下载 `whisper:small`（按 revision + 每文件 SHA-256 校验），真转写 WAV 夹具并断言 `clean_transcript` 后仍含关键词、`en_stop`/`fr_stop` 能到 `is_stop`、静音与咳嗽不含任何指令词。开关 `FREEFALL_STT_E2E=1`，CI 新增 `speech-tests` job（缓存 `~/.freefall/models`）。

W3-B 的实质：找到真洞——"动作无变化"被拒后，系统邀请模型只回 `done`（#624 契约），而模型的点击被 UIPI 拦下时也能这样蒙过去。修法：这种"无动作 done"要求更高置信度（0.8），#624 的已完成任务仍能正常 done。

### W3 补能力：中文语音（SenseVoice）选型结论

**结论：不引 sherpa-onnx，沿用现有 onnx-asr + onnxruntime 路径，只升 onnx-asr 0.13.0 → 0.14.0。**

依据：
- onnx-asr 0.13.0 没有 SenseVoice 适配器；0.14.0（MIT，纯 Python wheel，依赖仍只有 `numpy>=1.23.5`）内置 `SenseVoice`（`model_type: sensevoice`），本地文件只需 `model.int8.onnx` + `vocab.txt` + `config.json`，语言槽 `auto/zh/en/yue/ja/ko`，每句可传 `language`，`itn` 默认开启（输出标点）。
- 完全复用现有 `local_speech.py`：`install()`/`installed()`/`_verified_file()`/`Model.transcribe()` 不变；`sensevoice:small` 走同一 `freefall speech-model install <spec>` 与离线 SHA-256 校验；未新增依赖、未换底座、未改 `stt.py` / `vad.py` / `utterance.py` 契约（`clean_transcript`、`is_stop` 原样生效，VAD 门保留）。
- 模型：`istupakov/sensevoice-small-onnx` rev `8c681e60a8db3775512a35ae84c2b84266ab826e`，int8 权重 242,918,783 字节；`vocab.txt` 与 `config.json` 各自钉 SHA-256。
- 语言提示按上游 `hint_languages` 语义：`zh/en/yue/ja/ko` 逐句传 `language`；空/其它语言回落模型默认 `auto`（与 parakeet 同为 `languages=()` 自检测；`_knows` 另认这 5 个语言码，中文回退排序把 SenseVoice 排在 Whisper 前）。`language_fallback` 不触发 Canary 式固定语言警告。
- 许可（如实记录的边界）：onnx-asr MIT；SenseVoice 权重为阿里巴巴 **FunASR Model Open Source License v1.1**（非 OSI，不在严格 MIT/Apache-2.0/BSD 白名单内）。官方 `MODEL_LICENSE.md` 明确允许商用、可修改与随安装包再分发，要求署名并保留 SenseVoiceSmall 名称；已在 README 语音表注明。若必须严格限于 MIT/Apache-2.0/BSD，则此模型不可用，需退回人工裁决。
- Windows 界面最小同步（不重写界面）：`clients/windows-app/src-tauri/src/speech.rs` 的 `MODELS` 首项加 `sensevoice:small`（243 MB，`best_ready()` 优先选中）、`ui/index.html` 语音下拉加一项、`ui/app.js` 标签按 spec 显示；README 语音表加一行。
- 测试：`tests/test_speech_real_model.py` 新增中文安装哈希、中文转写（带 zh 提示与空提示/auto）、中文停止词 `is_stop`、中文安静/咳嗽不含指令词；`tests/test_canary_language.py` 新增 SenseVoice 语言提示与加载参数断言；`tests/test_speech_fallback.py` 更新中文回退排序断言；`tests/fixtures/voice/zh_open_type.wav`（"打开记事本"）与 `zh_stop.wav`（"停止"）为 16 kHz 单声道 16-bit，用本机 Windows SAPI 中文语音合成后重采样生成。
- 本地证据（真模型、非 mock）：`FREEFALL_STT_E2E=1 python -m pytest tests/test_speech_real_model.py -rs -v` → **11 passed in 20.97s**；实际转写：`zh_open_type` → "打开记事本。"（`zh` 与空提示均同）、`zh_stop` → "停止。"（`is_stop=True`）、静音 → "我。"、咳嗽 → "被。"（均不含指令词）。
- **CI 证据**：run **53187719479**（`4a95775`，speech-only）→ 全绿：`speech-tests` `runtime_available: True`、真模型 **11 passed in 22.83s**、语音 4 文件 **146 passed in 39.14s**；`brain-tests` **17823 passed / 248 skipped / 0 failed**（46m38s）。run **53187746301**（同提交，临时分支 `w3-ci-tests`，tests-only）→ 全绿：`rust-tests` success、`brain-tests` 17823 passed / 248 skipped（49m52s）。
- CI：`speech-tests` 缓存键更新为 `stt-whisper-small-sensevoice-small-${runner.os}-v1`，首次跑会一并缓存两个真模型。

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
- **预发布 Release `w3-0.6.0`**（`32a8c01`）：setup.exe（64.9 MB，sha256 fce4a317…）+ portable.zip（100.6 MB，sha256 f3356302…）+ SHA256SUMS，本地 `sha256sum -c` 两项 OK、冒烟 stderr 为空；链接 <https://github.com/zhudong1314/freefall-windows/releases/tag/w3-0.6.0>
- **run 53213657995（`32a8c01`，`scope=all`）→ 全绿**：四个 job 全部 success——`brain-tests` / `speech-tests`（真模型 11 passed）/ `rust-tests`（cargo test 172 passed + 全 workspace check + Tauri check）/ `build`（NSIS setup exe + 便携 zip + SHA256SUMS + 30 秒冒烟 `alive=True`）；含中文语音的 0.6.0 安装包已产出
- **run 53187719479（`4a95775`，`scope=speech-only`）→ 全绿**：`speech-tests` 真模型（whisper:small + sensevoice:small）11 passed、语音 4 文件 146 passed；`brain-tests` 17823 passed / 248 skipped（46m38s）；中文语音合入验收通过
- **run 53187746301（`4a95775`，临时分支 `w3-ci-tests`，`scope=tests-only`）→ 全绿**：`rust-tests` success（Tauri speech.rs/设置页改动）、`brain-tests` 17823 passed / 248 skipped（49m52s）
- **run 53172190319（`f205ecc`，`scope=tests-only`）→ 全绿**：`brain-tests` **17812 passed / 244 skipped / 0 failed**（44m24s）、`rust-tests` success；W1 合并验收通过
- run 53165284968（`6c0edea`，`scope=tests-only`）→ 失败：`brain-tests` 7 failed + 跑到 88% 被 40 分钟上限取消；修复见 `f205ecc`
- **run 51928138017（`54ce2f5`，`scope=all`）→ 全绿**：三个 job 全部 success，产物已发预发布
- **run 52051886855（`80ddbcf`，`scope=speech-only`）→ speech-tests 绿**：`runtime_available: True`、真模型 `7 passed in 12.91s`、语音相关 4 个文件 `107 passed in 24.68s`
- **run 52053490537（`9d8fb1d`，`scope=tests-only`）→ 全绿**：`brain-tests` **9086 passed / 153 skipped / 0 failed**（15m42s，比 W2 基线多 11 条新测试）、`rust-tests` success；覆盖 W3-A/B/C/I
- run 52053140384（`3063c52`）被同分支新 run 取消（并发组 `cancel-in-progress`），不单独计证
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

1. **托盘/浮层/麦克风/中文识别/点击/Esc/30 分钟均未经真机验证** → 用户已于 2027-01-02 回传真机验收：**7 项全部正常**（安装/托盘浮层/语音出字/微信点击/双 Esc/UIPI 提示/数据目录）。30 分钟稳定性（W3-H）仍待 W4 后真机跑。注意：本次验收用的是 w2-0.3.1（不含 SenseVoice），中文语音真机复测等 scope=all 新包。
2. **语音链路在 CI 里没跑**：已解决——`speech-tests` job 装 `.[dev,local-stt]` 真跑模型（W3-A run 52051886855；中文语音 run 53187719479，whisper:small + sensevoice:small 双模型真转写全绿）。托盘/浮层/点击/Esc 仍需真机验收。
3. **Windows 供应链缺口**：密钥目录的 POSIX 权限检查在 Windows 被跳过（3 条测试），ACL 等价检查未补（W1 合入 0.6.0 后，ChatGPT 套餐的 Codex 信任检查已由上游 `winacl` 实现）。
4. **Codex 在 Windows 无受信任实现**（14 条测试跳过）——W1 合入 0.6.0 后已由上游 `winacl` 实现（public #282），此条作废。
5. **exe 未签名**：SmartScreen 会拦一次；签名不在 W0–W3 范围。
6. **中文语音模型**：已接入 `sensevoice:small`（SenseVoice 语言槽 zh/en/yue/ja/ko，int8 243 MB，走现有 onnx-asr 0.14.0 + onnxruntime，不引 sherpa-onnx）。本地真转写通过（11 passed）；许可边界与署名义务见上节。
7. `build-msi.ps1 -Version` 默认值仍是旧的（不参与交付，无影响）。
8. 146 条 skip 的分类与处置建议见 `docs/handoff/W3-input.md`。

## 下一步第一件事（W3）

> 最新：`w3-0.6.0`（commit `32a8c01`，构建 run 53213657995）已发预发布，用户已真机试用并回传三条痛点（见上节「W3 真机试用反馈」）。
> 当前优先：W3-K 最大轮次设置 → W3-L 授权方式设置 → W3-J 本地模型可用性/诊断 → 再按证据做 W3-G/E/F/D 阶段 2。
> 注意：w2-0.3.1 预发布构建于中文语音合入之前，**不含 SenseVoice**；真机测中文识别请用 `w3-0.6.0`。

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


## W4 真机复测反馈 + Skydive 式实时语音与纯黑灵动岛（2027-01-02，commit `cfeebee`）

### 用户真机反馈（w4 / artifact `freefall-windows-21`，commit `048da67`）
| 反馈 | 根因/证据 | 处理 |
|---|---|---|
| 语音不够好使 | `brain.log`：`sensevoice:small has no key, so push to talk is off` 后兜底 `SpeechOff` | `cli.py` 本地语音白名单漏 `sensevoice`，已补；`test_local_speech_needs_no_key` 参数化为 parakeet:v3 + sensevoice:small（用户要求不过严）。随包大脑实测 6 个本地 spec 均不再报缺 key |
| 授权太烦 | 每次任务/每步确认 | 三档：`full` 完全访问 / `scoped` 部分访问（默认）/ `stepwise` 逐步确认；旧 ask/auto 归一化为 scoped；Drive/Background 不再弹任务级授权窗；full 在客户端 confirmer 直接放行；中/繁/英文案补齐（提交 `9b33040`） |
| 灵动岛挡鼠标、不好看 | 460×84 窗口未穿透、玻璃胶囊 | 先改方案 2 可交互面板并加点击穿透（`track_island` 60ms 轮询 `GetCursorPos` + `island_hit` 矩形切换 `set_ignore_cursor_events`）；用户随后要求 Skydive 原版体验，改为纯黑 4 档形变灵动岛（见下） |

### 本轮：Skydive 式实时语音 + 纯黑 4 档灵动岛（`cfeebee`）
调研结论：上游 Freefall 0.6.0 自带全双工 Live 引擎（`src/freefall/live/`：Gemini Live / OpenAI Realtime / Qwen / fake，`LiveAgent` 已处理实时字幕、打断、工具调用、回声过滤；协议已有 live.start/stop/state/transcript/activity 与 MediaKind::VoiceOut），macOS 已接，Windows 未接。开源可缝合参考：Wind（`anshkumarjain2/skywindows-voice`，MIT，4 档纯黑岛+常驻 VAD）、earshot（`nirajkhetre/earshot`，MIT，实时字幕/打断/弹簧动效）、X-Whisper（MIT，Tauri 岛内流式字幕/波形）、floatingbar（MIT，Tauri 审批交互）；crest/Atoll-Island 为 GPL-3.0 仅参考不合并。

- **大脑**：新增 `src/freefall/live/local.py`（`LocalListener`）：`live.start {provider:"local"}` 时用 EnergyVAD 对实时麦克风流分段，说话中每 0.7s 推 `live.transcript` partial，结束推 final 并交 `Session.local_utterance`；任务运行中说话先 `stop(reason="User input interrupted the task")` 再执行新话；`live.stop` 关闭本地监听并广播 `live.state on=false provider=local`；与云端 Live 互斥。音频不出本机，不需要 key。
- **打断后接着做**：`Session.stop()` 记住被打断任务的标题（`resume_title`）；下一条用户请求若是「继续/接着/continue/go on/resume…」（`is_resume`，含语音、输入框、按住说话），`start(resume=True)` 以原任务继续，其他新请求会清掉它。云端 Live 由模型上下文自然续做。
- **Rust 协议/核心**：客户端协议新增 `LiveStart/LiveState/LiveTranscript/LiveActivity/Speaker` 与 BrainEvent 解析；`Client::start_live/stop_live/interrupt`；`set_voice_handler` 把 VoiceOut 帧交给播放器；live 会话在 session.create 里声明 `live` + `voice.out` 能力。
- **Windows Tauri**：新增 `live.rs` 实时会话线程（cpal 常驻麦克风推流 + 麦克风 RMS 电平、扬声器 `Player` 24k 重采样播放/打断 flush、1s 截屏、复用确认窗与操作浮层、Esc 双按结束）；`voice.rs` 新增 `Player`；设置新增 `realtime`（off/local/Gemini Live 1/4/Duplex/OpenAI Realtime，默认 local）与 `realtime_speak`；命令 `realtime_toggle/stop/status`；`stop_task` 在实时中改为打断当前动作保留聆听；主面板新增「实时语音」按钮、实时字幕/状态行；设置→语音新增实时语音卡片与对应 Key 输入槽（Gemini/OpenAI Key 仍存 Windows 凭据管理器）。
- **灵动岛重写**（`island.html/css/js`，纯黑 4 档）：tier-1 收起黑胶囊（132×34）→ tier-2 实时/任务胶囊（声波随真实麦克风/语音电平跳动、实时字幕、计时、停止）→ tier-3 确认/状态胶囊（允许/拒绝直接上岛）→ tier-4 悬停展开控制卡（双方实时字幕、实时开关、输入任务、打开主面板、停止、回中/拖动）；非胶囊/面板区域点击穿透；窗口 440×320 容纳展开卡；繁中/英文案同步。
- **本地验证**：
  - `cargo check --manifest-path clients/windows-app/src-tauri/Cargo.toml` 通过（无警告）；
  - `cargo test --manifest-path clients/windows-app/src-tauri/Cargo.toml --lib` → **23 passed**（含新 `realtime_mode_defaults_to_local_and_keeps_known_specs`）；
  - `cargo test -p freefall-protocol -p freefall-windows --manifest-path clients/Cargo.toml` → 全过；
  - 注：`clients/core/tests/ui_hooks.rs::the_owner_proof_goes_in_session_create_only_when_set` 在基线 `a99089b` 上同样失败（测试自身未带 owner proof），CI 只跑 `cargo test -p freefall-windows` 不跑该测试，本轮未动它；
  - Python：`tests/test_live_local.py` 7 条用随包大脑 + 注入补丁模块跑通（partial/final 回调、关闭结束活动、停止/打断/继续/停止词、local live.state 开关）；`node --check` 全部前端脚本通过；
  - 灵动岛用 Edge 无头浏览器 + mock Tauri 驱动验证：4 档切换、实时字幕、确认按钮调用 `answer_confirm`、展开卡、打断状态、zh-TW 本地化、点击矩形上报均正常，并截图检查视觉。
- **CI**：
  - run **53260115876**（`0a5ab19`，scope=all）：四 job 全绿，产物 artifact `freefall-windows-24`（264 MB，含 setup exe + 便携 zip + SHA256SUMS）。
  - run **53273056033**（`cfeebee`，scope=all）：rust-tests ✅、speech-tests ✅、build ✅，**brain-tests ❌ 17 failed / 17813 passed / 248 skipped**（54m13s）。根因：新增的本地监听器占用 `Session.local`，而它原本表示「无 WebSocket 本地会话」布尔标志（`self.local = ws is None`，多处 `if self.local:` 与测试 `s.local = False`）。结果 `live_start`/`live_stop` 把布尔值当监听器，额外发 `live.state`、`act` 被取消；`__new__` 构造的测试 Session 访问 `self.local` 报 AttributeError；`self.local=None` 让 7 条 app_notes 与 observe/fallback/run_task 走错分支。17 条失败（7 app_notes + 6 live + first_audio + observe + fallback + run_task）全部由此引起。
  - **修复提交 `d467729`**：本地监听器改名 `self.local_listener`（`Session` 类体加默认 `local_listener = None`、`resume_title = None` 兼容 `__new__` 测试对象），`__init__`/`media`/`live_start`/`local_live_start`/`live_stop` 等全部改用新属性；`self.local` 保持原语义；`tests/test_live_local.py` 适配并新增 `test_local_live_start_and_stop_report_live_state`（断言 `brain.local is False` 不被改写）；`live.rs` 为 `Commands`/`TaskUpdated` 上报 agent 活动。本地验证：`tests/test_live_local.py` 7/7 通过；`tests/test_live.py` 6 条原失败用例（agent e2e、act 拒绝、protocol events、act blocks、batch holds、target lookup）全部通过；`Session.local is True`、`run_task` 模式校验、`__new__` 会话默认值检查通过；`py_compile` 通过。修复后 run **53280805729**（`3ebd45e`，scope=all）：rust-tests ✅、speech-tests ✅、build ✅（artifact `freefall-windows-26`，264 MB）；brain-tests **1 failed / 17832 passed / 246 skipped**（47m08s）——17 条失败全部消失，仅剩 `tests/test_cli_capture_loss.py::test_capture_loss[startup]`（`turns == [1]` 实得 `[2]`，`fps=100` 截屏线程与规划器启动竞态；本地用 pytest 连跑 5 次全过，与本轮改动路径无关，判为偶发）。

### 修复后质量加固（提交 `8b7d91d` / `e79ebb2`）
- **云端 Live 不再被本地 STT 误拒**：`stt=sensevoice:small`（用户当前设置）时，`voice_stays_local(cfg)` 会让 `live.start` 直接拒绝云端 Live（"sensevoice:small is in use on this Mac"），Gemini/OpenAI 永远起不来。现在 owner 应用（带 owner token）显式选择的 provider 视为用户同意，放行；无 provider 的默认/其他客户端仍按上游语义拒绝（保留 `test_voice_local.py` 的拒绝语义）。
- **Gemini Duplex 模式 ID 修正**：`gemini-live-duplex:gemini-live-duplex-1` 的 vendor `gemini-live-duplex` 大脑不认识（`LIVE_VENDORS` 只有 `gemini-duplex`），真机选它必报 unknown live provider；改为 `gemini-duplex:gemini-live-duplex-1`（`settings.rs` + `index.html`）。
- **`realtime_speak` 默认改为 true**：OpenAI Realtime 开箱即语音回复（本地模式不受影响；Gemini Live 原生音频本来就会说）；设置页仍可关闭。
- **本地实时加固**：`stt=off` 时明确报 "Pick a speech model..." 不再假启动；任务运行中听到「继续」不再停掉当前任务；用户活动状态用 `_activity` 按变化上报（转写中被关闭也不会让波形卡住）；转写错误带 `describe_error`（截断 240）；音频队列 60 块（约 6 秒）；开启本地实时时后台 `warm()` 预热语音模型，首条字幕更快。
- **灵动岛**：用户 final 字幕/说话结束进入「思考中」后 6 秒无 agent 事件自动回落「正在聆听」，避免说「停止」等不启动任务时卡在思考中。
- **本地验证**：`tests/test_live_local.py` 12/12（新增 off 拒绝、忙时继续、owner 云端 Live 放行、无 provider 仍拒绝、转写中关闭活动结束）；原 `test_live.py` 6 条失败用例全过；`cargo test --lib` 23 passed；无头 Edge 灵动岛 8 状态预览通过；`py_compile` / `node --check` 通过。

- **提交 `69a71b0`**：`live.rs` 实时会话补上后台模式需先选共享应用、接管模式需先同意说明的前置校验（与普通任务一致）；本地实时不再打开扬声器设备（无语音输出，避免无输出设备时白等 5 秒）。
- **最终验证 run 53286896946**（`69a71b0`，scope=all，2027-01-02 10:49Z 启动）：**四 job 全绿**——`brain-tests` success（~48 分钟）、`speech-tests` success、`rust-tests` success、`build` success（NSIS setup exe + 便携 zip + SHA256SUMS + 30 秒冒烟）。产物 artifact **`freefall-windows-28`**（264 MB，id `18462730041`，2027-01-16 过期）。真机复测清单见 `state.json` 的 `next_step`。
