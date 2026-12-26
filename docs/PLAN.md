# PLAN — Windows 稳定版（可商用）

目标一句话：把本项目做成 **Windows 10/11 可稳定使用** 的版本，并允许商用。
底座全部 MIT / Apache-2.0，**严禁**任何 `starixs/StarDive` 代码（PolyForm 非商用）。

## 一、技术底座（已定，不改）

| 部件 | 仓库 | 许可 |
|---|---|---|
| 大脑 + 执行端（Python + Rust） | `walidboulanouar/freefall` | MIT |
| Windows 桌面界面（托盘 / 浮层 / 设置） | `lingdujieshuo/freefall-windows` | MIT |
| 中文语音识别 | SenseVoice + `sherpa-onnx` | Apache-2.0 |

## 二、6 个窗口

| 窗口 | 主题 | 交付物 | 出口判据（可验证） |
|---|---|---|---|
| **W0** | 立项与地基 | fork、`PROGRESS.md` / `AGENTS.md` / `state.json` / `docs/PLAN.md`、`.github/workflows/windows-build.yml` | 分支 `w0-setup` 已推；至少 `brain-tests` 有一次绿色 run 并记录 run id |
| **W1** | 缝合主干 | 把 base 主干合进界面层仓库 | `cargo check --manifest-path clients/Cargo.toml -p freefall-windows --target x86_64-pc-windows-msvc` 绿 |
| **W2** | 打包与装机 | MSI + NSIS exe + 便携 zip + `SHA256SUMS` + 冒烟 | 验收 1、2、3 全过 |
| **W3** | 中文语音 | SenseVoice + sherpa-onnx 接入，中文模型本地可用 | 验收 4、5 全过（10 句中文指令 ≥8 正确） |
| **W4** | 执行与急停 | UIA 点击、托盘/浮层交互、双按 Esc 急停 | 验收 6、7 全过 |
| **W5** | 稳定性与商用 | 30 分钟长跑、日志审查、许可证/NOTICE 审计、发布说明 | 验收 8 全过 + 许可清单全绿 |

每个窗口结束时必须更新 `PROGRESS.md` 并输出交接卡。

## 三、终局 8 条验收（全项目共用）

1. 安装包装上不报错。
2. 便携版解压即用。
3. 托盘 + 浮层正常出现。
4. 麦克风授权通过、中文识别可用。
5. 10 句中文指令识别正确 ≥ 8。
6. 让它点一个按钮能点对。
7. 连按两次 Esc 急停生效。
8. 连续 30 分钟不崩、日志无未处理异常。

> 判据只认证据：CI run id、测试输出、装机截图或用户实测结论。不接受「应该可以」。

## 四、禁止项

- 不重写界面层，不换底座（界面层与主干都是 MIT，动它们等于白干）。
- 不改 `LICENSE` / `NOTICE` / 版权声明。
- 不使用、不引用 `starixs/StarDive` 的任何代码（PolyForm Noncommercial）。
- 提交前若引入新依赖，许可必须落在：MIT、Apache-2.0、BSD-2/3、ISC、PSF-2.0、MPL-2.0 等宽松清单内（与 `ci.yml` 的 `allow-licenses` 一致）。

## 五、窗口之间的传递

下一个窗口不依赖对话记忆，只读三个文件，顺序固定：
`PROGRESS.md` → `AGENTS.md` → `docs/PLAN.md`。
