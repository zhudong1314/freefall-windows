// Shared by the panel, approval window and screen overlay.
"use strict";
const ui = (() => {
  let language = "zh-CN";
  let theme = "system";
  const system = matchMedia("(prefers-color-scheme: dark)");
  const t = (zh, en) => {
    if (language === "zh-TW") return traditionalChinese.get(zh) ?? zh;
    return language === "en" ? en : zh;
  };
  const labels = {
    Connecting: ["连接大脑…", "Connecting…"], Capturing: ["截取共享画面…", "Capturing screen…"],
    Submitted: ["已发送，等待接收…", "Submitted…"], Recording: ["录音中，松开发送…", "Recording… Release to send"],
    Thinking: ["思考中…", "Thinking…"], Working: ["执行中…", "Working…"], Listening: ["待命", "Ready"],
    Paused: ["已暂停", "Paused"], Waiting: ["等待中…", "Waiting…"], Checking: ["检查中…", "Checking…"],
    Transcribing: ["识别语音…", "Transcribing…"], Done: ["完成", "Done"], "Waiting for you": ["等待确认", "Waiting for approval"],
  };
  const messages = new Map([
    ["大脑还在启动，请稍等几秒", "The engine is starting. Try again in a few seconds."],
    ["先输入要做的事", "Enter a task first."],
    ["接管模式需要先在设置里阅读并同意说明", "Read and accept the Drive instructions in Settings first."],
    ["后台模式只能操作一个应用：先在“共享范围”里选一个应用", "Select an app for Background mode first."],
    ["未能确认 Windows 记事本在前台，已停止，避免在其他窗口输入。", "Stopped because Windows Notepad is not in the foreground."],
    ["已停止", "Stopped"], ["完成", "Done"], ["任务被大脑停止", "Task stopped by the engine"],
    ["已授权本次任务，结束后自动失效", "Approved for this task only"],
    ["本次任务逐步确认", "Step-by-step approval enabled"],
    ["完全访问：本次任务不再确认，双按 Esc 随时停止", "Full access: no more prompts this task. Press Esc twice to stop."],
    ["部分访问：敏感操作才会确认", "Scoped access: only sensitive actions ask."],
    ["本次任务未授权或已超时，未执行操作", "Approval declined or timed out. No actions taken."],
    ["已打开 Windows 记事本", "Opened Windows Notepad"],
    ["已打开并核对 Windows 记事本（notepad.exe）", "Opened and verified Windows Notepad (notepad.exe)"],
    ["你按了两次 Esc，已全部停止", "Stopped by double Esc"],
    ["本次未执行鼠标、键盘或控件操作", "No mouse, keyboard or control actions were performed."],
    ["共享整个主屏幕", "Entire primary display"], ["刚刚录制的语音指令", "The voice request you just recorded"],
    ["接管", "Drive"], ["后台", "Background"],
    ["上一个任务还在进行，先停止它", "Stop the current task first."],
    ["录音超时，已取消。请按住说话，松开后发送。", "Recording timed out. Hold to talk and release to send."],
    ["没有获取到首帧，请检查共享范围和目标窗口是否可见，再试一次。", "No frame captured. Check the selected scope and window visibility."],
    ["大脑在 15 秒内没有接收任务。请点击右上角状态，查看日志并重启大脑。", "No acknowledgement after 15 seconds. Open the status menu to check logs and restart."],
    ["模型 20 秒没有回应：本机大模型看一张截图可能要几十秒，请稍等；一直没反应就点右上角“就绪”看大脑日志。", "No reply after 20 seconds. Local models can take longer. Open the status menu to view logs."],
    ["用于判断任务进度、操作风险，以及模型说“已完成”后是否真的完成（需要能看截图）。选「本地规则」时无法看截图确认，任务会在模型说完成后报“未确认”；建议选「使用规划模型」。", "Checks task progress, action risks, and whether a written done is really done (needs screenshots). With Local rules the done cannot be confirmed and the task ends unverified; use the planning model instead."],
    ["实时语音", "Live voice"], ["实时模式", "Realtime mode"], ["关闭", "Off"],
    ["本地实时 · 无需 Key", "Local listening · no key"],
    ["Gemini Live Duplex · 文字回复", "Gemini Live Duplex · text replies"],
    ["语音回复（把模型的回答读出来）", "Speak the model's replies"],
    ["像 Skydive 一样直接说话：常驻监听、实时字幕、随时插话打断并改口；说「继续」可以接着做被打断的任务。本地实时不需要 Key；Gemini Live / OpenAI Realtime 还能用语音回复。", "Talk naturally: it listens continuously, shows live captions and stops what it is doing when you speak again. Say continue to pick the interrupted task back up. Local needs no key; Gemini Live and OpenAI Realtime can also speak replies."],
    ["在主面板或灵动岛点「实时语音」开启。选云端实时模式时，麦克风音频会发给该模型，本地语音转文字会暂停；选本地实时不需要 Key。", "Turn it on with the Live button in the panel or on the island. With a cloud Live model the microphone audio goes to that model, so local speech-to-text pauses; Local listening needs no key."],
    ["实时聆听中", "Listening live"], ["实时中 · 本地", "Live · local"], ["实时中", "Live on"],
    ["本地实时", "Local live"], ["关闭实时", "Stop live"],
    ["实时语音已开启（本地监听，无需 Key）", "Live voice on (local listening, no key)"],
    ["实时语音已开启 · ", "Live voice on · "], ["实时语音已关闭", "Live voice off"],
    ["实时语音已开启，直接说话即可", "Live voice is on: just speak"],
    ["先在 设置 → 语音 → 实时语音 里选择模式", "Choose a realtime mode in Settings → Voice → Realtime voice first"],
    ["实时语音已经开启", "Live voice is already on"], ["实时语音已停止", "Live voice stopped"],
    ["正在聆听…", "Listening…"], ["正在听…", "Listening to you…"], ["正在回答…", "Speaking…"],
    ["已打断 · 继续聆听…", "Interrupted · listening…"],
    ["允许", "Allow"], ["拒绝", "Deny"], ["请确认本次任务", "Approve this task"], ["请确认这一步", "Review this step"],
  ]);
  function message(s) {
    if (!s || language === "zh-CN") return s;
    if (language === "zh-TW") {
      if (traditionalChinese.has(s)) return traditionalChinese.get(s);
      if (s.startsWith("LocModel 里正在运行的模型不能看图")) {
        return "請在 LocModel 選擇可辨識圖片的視覺模型並載入視覺元件（mmproj）。";
      }
      // Keep app names and diagnostic details intact.
      return s.replace(/^只共享 (.+) 的窗口$/, "只分享 $1 的視窗")
        .replace(/^超过 (\d+) 秒，任务已结束$/, "超過 $1 秒，任務已結束")
        .replace(/^大脑没有运行：在设置里保存一次可重新启动$/, "引擎尚未執行，請在設定中儲存一次以重新啟動")
        .replace(/^大脑没有运行：/, "引擎尚未執行 · ")
        .replace(/^找不到正在运行的 /, "找不到正在執行的 ")
        .replace(/^已松开: /, "已放開 · ")
        .replace(/^启动系统记事本失败：/, "啟動系統記事本失敗 · ")
        .replace(/^打开麦克风失败: /, "開啟麥克風失敗 · ")
        .replace(/^麦克风: /, "麥克風 · ")
        .replace(/^凭据管理器拒绝保存 (.+)，本次运行有效$/, "認證管理員無法儲存 $1，僅本次執行有效");
    }
    if (s.startsWith("LocModel 里正在运行的模型不能看图")) return "Choose a vision model in LocModel and load its vision component (mmproj).";
    return messages.get(s) || s.replace(/^大脑没有运行：/, "Engine offline · ").replace("在设置里保存一次可重新启动", "Save in Settings to restart").replace(/^找不到正在运行的 /, "App not running · ").replace(/^只共享 (.+) 的窗口$/, "Only $1").replace(/^超过 (\d+) 秒，任务已结束$/, "Time limit reached ($1 s)").replace(/^已松开: /, "Released: ");
  }
  const dark = () => theme === "dark" || (theme === "system" && system.matches);
  function paint() {
    document.documentElement.dataset.scheme = dark() ? "dark" : "light";
  }
  function apply(lang, color) {
    language = ["zh-TW", "en"].includes(lang) ? lang : "zh-CN";
    theme = color || "system";
    document.documentElement.lang = language;
    paint();
    for (const [attr, property] of [["en", "textContent"], ["title", "title"], ["placeholder", "placeholder"]]) {
      for (const node of document.querySelectorAll("[data-" + attr + "]")) {
        const saved = "zh" + attr;
        if (!(saved in node.dataset)) node.dataset[saved] = node[property];
        node[property] = t(node.dataset[saved], node.dataset[attr]);
        if (property === "title") node.setAttribute("aria-label", node.title);
      }
    }
  }
  // Register before fetching so a slow initial response cannot overwrite a newer choice.
  async function follow() {
    let updated = false;
    await window.__TAURI__.event.listen("appearance", e => { updated = true; apply(...e.payload); });
    const prefs = await window.__TAURI__.core.invoke("get_appearance");
    if (!updated) apply(...prefs);
  }
  system.addEventListener("change", paint);
  paint();
  return { t, message, apply, follow, dark, label: key => labels[key] ? t(...labels[key]) : key };
})();
