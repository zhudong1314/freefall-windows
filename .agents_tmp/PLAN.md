# 1. OBJECTIVE

本窗口只做 **W1（缝合主干）**，采用「**快照同步 + 三方 apply**」而不是 `git merge`。把上游 base（`walidboulanouar/freefall`，MIT，`0.3.1`）的内容同步进 Windows 界面层仓库（`lingdujieshuo/freefall-windows` = `freefall 0.2.0` 快照 + 自有 Tauri 层，**与 base 无共同祖先**），保留界面层与既有 Windows 适配，不重写界面层。

**W1 完成判据（缺一不可，只认输出与 run id）**
1. `cargo check`（Windows 客户端 crate `freefall-windows`，`--target x86_64-pc-windows-msvc`）绿；
2. `cargo check`（Tauri crate `freefall-desktop`，`clients/windows-app/src-tauri`）绿；
3. CI `Windows Build` 的 `rust-tests` job 绿并记录 run id（该 job 至今没真跑过）。

注意：`cargo check` 只证明 API 对得上，**不证明能跑**；能跑要等 W2 的冒烟。**W1 报编译绿后先停一次**，等总指挥确认打包参数（版本号、是否内置模型、签名方式）再开 W2。不换底座、不改 LICENSE/版权声明、不碰 StarDive（PolyForm 非商用）。

# 2. CONTEXT SUMMARY

- **仓库关系（须写进 `AGENTS.md`）**：`lingdujieshuo/freefall-windows` = `freefall 0.2.0` 快照 + 自有 Tauri 层，**与 base 无共同祖先**（不是真 fork，`git merge-base` 为空）。因此 W1 **不用 `git merge`**，用快照同步。
- **环境**：Linux 容器，**没有 Windows**；Windows 构建/测试只在 GitHub Actions `windows-latest`。用户 `zhudong1314`，token 在 `GITHUB_TOKEN`；Windows 实机验收由用户完成。
- **磁盘现状**：工作区根 `/workspace/project` 是空 git 仓库（代码代理在此工作）；`/workspace/w0-staging/` 是 W0 舞台（`AGENTS.md`/`PROGRESS.md`/`state.json`/`docs/PLAN.md`/`windows-build.yml`）；`/workspace/_inspect/fw`（`freefall-windows` 浅克隆 depth=1）与 `/workspace/_inspect/fb`（`freefall` 浅克隆 depth=1）**仅供比对、本地无 tag**，真正分类要在**完整克隆**上做。
- **已核对的数量（总指挥口径，需在 Step 0 复现确认）**：两仓库约 **685 个共享路径**、**52 个独有文件**；`git checkout base/main -- .` 只能保护 52 个独有文件，**685 个共享路径里界面层可能改过（Windows 采集/输入适配常落在这些路径）**，无条件覆盖 = 静默丢失，`git` 不报警。
- **基线（已存在）**：`brain-tests` = **4313 passed / 91 skipped**（好的基线；91 条 skip 原因要在 Step 6 导出）。`rust-tests` **至今没真跑过**（本窗口必须让它真绿）。当前 commit 号要写进 `PROGRESS.md`「上次通过的检查」。
- **结构事实**：Rust 工作区根在 `clients/`（非仓库根）；Windows 客户端交叉检查走仓库自带 `make check-windows`（钉死工具链 `1.98.1`，`rustup target add x86_64-pc-windows-msvc`，**无需 linker**）。`clients/windows-app/src-tauri` 是**独立** Cargo workspace（crate `freefall-desktop`，`frontendDist=../ui` 为静态文件、无前端构建步骤），其依赖 `tauri/wry` 在本机 Linux 直接 check 会拉 GTK/WebKit 系统库 → 优先放到 `windows-latest` CI 里 check。
- **约束/红线**：`RUST_TOOLCHAIN=1.98.1`；不设 `CARGO_TARGET_DIR`；`docs/` 是 Pages 根。**B 类文件不得覆盖**（必须改先报总指挥并附 diff）；**Tauri 层适配若 >1 天工作量即停工**，给三选项（改调用 / 收窄功能 / 锁定旧 core 版本）；保留 base 的 LICENSE 与版权声明；不引入 StarDive；**只认 `cargo check` 输出与 CI run id，不接受「应该能编译」**。

# 3. APPROACH OVERVIEW

因为两仓库**无共同祖先**，不 `git merge`，改用「先分类、再三方 apply」的快照同步：

1. **先分类后动手（Step 0）**：在**完整克隆**上把约 685 个共享路径分成三类——**A** 与 base 0.2.0 完全一致（可安全覆盖）、**B** 界面层改过（逐个 review，**不得覆盖**）、**C** base 已删除（同步时 `git rm`）——计数与清单写进 `docs/handoff/W1.md`。0.2.0 基线优先用 `v0.2.0` tag，找不到就用内容近似的提交。
2. **三方 apply 代替覆盖（Step 1）**：`git diff <0.2.0基线>..base/main > /tmp/upstream.patch` 后 `git apply -3 /tmp/upstream.patch`；冲突处正是 B 类，会被**显式暴露**，比静默覆盖安全。
3. **兜底（Step 2）**：若 patch 落地太脏，退回「只覆盖 A 类 + 手工重放 B 类」。
4. **删除（Step 3）**：base 已删且落在 A 类范围的路径，`git rm`。
5. **两级编译验证，顺序不能反（Step 4）**：先 `cargo check -p freefall-windows --target x86_64-pc-windows-msvc`（客户端），再 check Tauri crate（`freefall-desktop`，优先在 `windows-latest`）。
6. **CI 收口（Step 5）**：推 `w1-sync`，触发 `Windows Build` 的 `rust-tests`（此前从未真跑），绿了才算 W1 完成并记 run id。
7. **交接与回填（Step 6）**：更新 `PROGRESS.md`/`state.json`/`docs/handoff/W1.md`，出交接卡；顺手导出 91 条 skip 原因到 `docs/handoff/W3-input.md`，并把当前 commit 号写进 `PROGRESS.md`。

选择理由：`git checkout base/main -- .` 会连同 685 个共享路径一起「整车覆盖」，界面层在这些路径上的改动会被静默抹掉；三方 apply 只改 base 真正动过的行，冲突即 B 类，可审计。

# 4. IMPLEMENTATION STEPS

**前置 — 仓库关系写进 `AGENTS.md`**
- **Goal**：让后续窗口不再误判为真 fork。
- **Method**：在 `AGENTS.md` 增加一句：`lingdujieshuo/freefall-windows = freefall 0.2.0 快照 + 自有 Tauri 层，与 base 无共同祖先。`
- **Reference**：`AGENTS.md` §1/§5。

**Step 0 — 定位 0.2.0 基线 + 出差异清单 + A/B/C 分类**
- **Goal**：在**完整克隆**上产出 →`docs/handoff/W1.md`：A/B/C 三张表 + 计数 + 基线 commit（预期约 685 共享 / 52 独有，需实测确认）。
- **Method**：
  - 完整克隆并取 base 全量：`git remote add base https://github.com/walidboulanouar/freefall.git` → `git fetch base main`（**不要 `--depth`**；`origin` 若仍浅先 `git fetch --unshallow`）。
  - 定位 0.2.0 基线：先 `git rev-parse v0.2.0`；无 tag 则找内容近似提交（比对已知 0.2.0 文件，如 `clients/Cargo.toml` 的 `version = "0.2.0"`、`pyproject.toml` 0.2.0）。
  - 共享/独有：`comm -12 <(git ls-tree -r --name-only HEAD) <(git ls-tree -r --name-only base/main)`；独有取两差集。
  - 分类：共享路径中，`git diff --quiet <基线> -- <path>` 为真 → **A**（与 0.2.0 一致）；界面层相对基线有改动且 base 也动过 → **B**（不得覆盖）；base 删除 → **C**。
  - `docs/handoff/W1.md` 记：基线 commit、A/B/C 各表与计数、B 类逐个 review 结论。
- **Reference**：`clients/`、`src/`、`docs/handoff/`。

**Step 1 — 三方 apply 上游补丁（代替覆盖）**
- **Goal**：把 base 相对 0.2.0 的改动以三方方式落到工作树，B 类显式暴露为冲突。
- **Method**：`git checkout -B w1-sync`；`git diff <基线>..base/main > /tmp/upstream.patch`；`git apply -3 /tmp/upstream.patch`；`git diff --name-only --diff-filter=U` 即冲突文件（应落入 B 类，逐一核对 `docs/handoff/W1.md`）。
- **Reference**：`/tmp/upstream.patch`、`docs/handoff/W1.md`。

**Step 2 — 兜底：patch 太脏则「只覆盖 A + 手工重放 B」**
- **Goal**：冲突过多时可控降级，绝不静默覆盖 B。
- **Method**：`git checkout -- .` 回滚 → `git checkout base/main -- <A 类路径>` 精确覆盖 A → B 类逐个手工应用（每处先 review，必要时先报总指挥附 diff）。
- **Reference**：`docs/handoff/W1.md`。

**Step 3 — 删除同步**
- **Goal**：base 已删除且属 A 范围的路径被移除。
- **Method**：对 **C** 清单执行 `git rm <path>`；若该路径界面层仍在用（属 B），保留并在 `docs/handoff/W1.md` 记录理由。
- **Reference**：`docs/handoff/W1.md`。

**Step 4 — 两级编译验证（顺序不能反）**
- **Goal**：先客户端、后 Tauri，逐级变绿。
- **Method**：
  - **a) 客户端（先过）**：`rustup target add x86_64-pc-windows-msvc --toolchain 1.98.1` 后 `cargo check --locked --manifest-path clients/Cargo.toml -p freefall-windows --target x86_64-pc-windows-msvc`（仓库等价物为 `make check-windows`：`--workspace --all-targets` + `RUSTFLAGS=-D warnings`）。
  - **b) Tauri crate（再过）**：`cargo check --manifest-path clients/windows-app/src-tauri/Cargo.toml`（crate `freefall-desktop`）；本机 Linux 会拉 GTK/WebKit 系统库，**优先在 `windows-latest` CI 执行**。
  - 记录每级「绿/红 + 报错条数」。**check 只证 API 对得上、不证能跑**；能跑等 W2 冒烟。
- **Reference**：`Makefile` 的 `check-windows`；`clients/windows-app/src-tauri/Cargo.toml`。

**Step 5 — 推 `w1-sync`，触发 CI `rust-tests`**
- **Goal**：`rust-tests` 真正跑绿并记录 run id。
- **Method**：`git push -u origin w1-sync`；`gh workflow run "Windows Build" --ref w1-sync -f scope=tests-only`；若 `windows-build.yml` 的 `rust-tests` 未覆盖 Tauri crate，则加一步 `cargo check --manifest-path clients/windows-app/src-tauri/Cargo.toml` 以保证 4b 在 CI 有证据。
- **Reference**：`.github/workflows/windows-build.yml`（`rust-tests` job）。

**Step 6 — 回填状态 + 交接 + 两件小事**
- **Goal**：状态可续传、W2 输入就绪、交接卡齐备。
- **Method**：
  - 更新 `PROGRESS.md`（阶段 W1、`rust-tests` run id、把**当前 commit 号写进「上次通过的检查」**）、`state.json`（`stage: W1`）、`docs/handoff/W1.md`（最终 A/B/C 计数与结论）。
  - 导出 `brain-tests` 91 条 skip 原因到 `docs/handoff/W3-input.md`：`python -m pytest -p no:cacheprovider -rs`（`-rs` 汇总 skip 原因；约 30 条为已知 Windows 跳过项，标注清楚）。
  - 出交接卡（四行回报，见 §5）。
- **Reference**：`PROGRESS.md`、`state.json`、`docs/handoff/W3-input.md`。

**红线（触碰即停）**
- **B 类文件不得覆盖**；确需改动先报总指挥并附 diff。
- **Tauri 层适配若 >1 天工作量即停工**，给出三个选项：改调用 / 收窄功能 / 锁定旧 core 版本；不擅自重写界面层。
- 保留 base 的 `LICENSE` 与版权声明；不引入任何 `StarDive`/非宽松许可代码。
- 不接受「应该能编译」，只认 `cargo check` 输出与 CI run id。

**W2 门禁**：W1 报编译绿后 **先停一次**，等总指挥确认打包参数（版本号、是否内置模型、签名方式）再开 W2，避免打出的包白打。

# 5. TESTING AND VALIDATION

**W1 交接卡（四行回报，缺一不可）**
1. A/B/C 三类文件各多少个（来自 `docs/handoff/W1.md`）。
2. `cargo check`（Windows 客户端 `freefall-windows`）：绿/红 + 报错条数。
3. `cargo check`（Tauri crate `freefall-desktop`）：绿/红 + 报错条数。
4. CI `rust-tests`：run id + 结论。

**W1 出口成功判据（证据只认 `cargo check` 输出与 CI run id）**
- 工作树无冲突：`git grep -n '^<<<<<<<\|^>>>>>>>'` 无残留；`git status` 干净。
- 客户端前置 check 绿：`cargo check --locked --manifest-path clients/Cargo.toml -p freefall-windows --target x86_64-pc-windows-msvc`（`make check-windows` 等价）。
- Tauri crate check 绿：`cargo check --manifest-path clients/windows-app/src-tauri/Cargo.toml`（在 `windows-latest`）。
- CI `Windows Build`（`scope=tests-only`，`windows-latest`，`RUST_TOOLCHAIN=1.98.1`）`rust-tests` 绿，run id 记入 `PROGRESS.md`。
- 版本事实：同步后 brain `pyproject.toml` = `0.3.1`，`tauri.conf.json` 仍 `0.2.8`；发布版本统一留待 W2。

**两件顺手小事（Step 6 完成）**
- `brain-tests` 基线 **4313 passed / 91 skipped** 已成立；导出 91 条 skip 原因到 `docs/handoff/W3-input.md`（`pytest -rs`；约 30 条为已知 Windows 跳过项），供 W3 直接使用。
- 把当前 commit 号写进 `PROGRESS.md`「上次通过的检查」，供将来定位。

**回归护栏 / 红线复核**
- `git diff --stat <0.2.0基线>..w1-sync -- <B 类路径>` 只应含界面层既有改动，**不得出现被 base 覆盖的痕迹**。
- 保留 `LICENSE`/版权声明；未引入 `StarDive` 或非宽松依赖（`ci.yml` 的 `allow-licenses` 清单不变）。
- 若 Tauri 适配超 1 天：停工并回报三选项，**不得擅自重写界面层**。

判定规则：通过 = 有 `cargo check` 输出或 CI run id。不接受「应该能编译」。W1 绿即停工等 W2 参数确认。
