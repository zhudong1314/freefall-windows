// The status island: a small top-center pill that mirrors the running task.
// Hover expands it into a compact panel (type a task, open the main panel,
// stop the task, drag to a corner); outside its visible pill/panel the window
// stays click-through, which the Rust side toggles from the rect reported here.
"use strict";

const { invoke } = window.__TAURI__.core;
const { listen } = window.__TAURI__.event;
ui.follow();
const tr = ui.t;
const $ = (id) => document.getElementById(id);

const pill = $("island");
const panel = $("panel");
const ask = $("ask");
let busy = false;
let expanded = false;
let panelHover = false;
let collapseTimer = null;
let hidePillTimer = null;
let hidePanelTimer = null;
let hitFrame = 0;

const STATES = {
  Recording: "recording",
  Transcribing: "transcribing",
  Thinking: "thinking",
  Working: "working",
  Checking: "thinking",
  Capturing: "working",
  Connecting: "thinking",
  Submitted: "thinking",
  Listening: "idle",
  Paused: "waiting",
  Waiting: "waiting",
  "Waiting for you": "waiting",
  Done: "done",
};

// Report the interactive rectangle (CSS px inside this window) so the Rust
// hit-test thread lets the mouse through everywhere else.
function reportHit() {
  if (hitFrame) return;
  hitFrame = requestAnimationFrame(() => {
    hitFrame = 0;
    const el = expanded ? panel : pill;
    if (el.classList.contains("hidden")) return;
    const r = el.getBoundingClientRect();
    invoke("island_hit", { x: r.left, y: r.top, w: r.width, h: r.height }).catch(() => {});
  });
}

function setState(state, label, detail, title) {
  pill.dataset.state = state;
  panel.dataset.state = state;
  $("state").textContent = label || "";
  $("detail").textContent = detail || "";
  $("pState").textContent = label || "";
  $("pDetail").textContent = detail || "";
  if (title !== undefined) {
    $("title").textContent = title;
    $("title").classList.toggle("hidden", !title);
    $("pTitle").textContent = title;
    $("pTitle").classList.toggle("hidden", !title);
  }
  $("stop").classList.toggle("hidden", !busy);
  $("stop2").classList.toggle("hidden", !busy);
  reportHit();
}

function idle() {
  busy = false;
  setState("idle", tr("待命", "Ready"), "", "");
}

function keepTitle(title) {
  return title === undefined ? $("title").textContent : title;
}

function expand() {
  if (expanded) return;
  expanded = true;
  clearTimeout(collapseTimer);
  clearTimeout(hidePillTimer);
  clearTimeout(hidePanelTimer);
  panel.classList.remove("hidden");
  pill.classList.add("leaving");
  requestAnimationFrame(() => requestAnimationFrame(() => panel.classList.add("open")));
  hidePillTimer = setTimeout(() => pill.classList.add("hidden"), 140);
  reportHit();
  setTimeout(reportHit, 280);
}

function collapse() {
  if (!expanded) return;
  expanded = false;
  panelHover = false;
  panel.classList.remove("open");
  pill.classList.remove("hidden");
  requestAnimationFrame(() => requestAnimationFrame(() => pill.classList.remove("leaving")));
  hidePanelTimer = setTimeout(() => panel.classList.add("hidden"), 200);
  reportHit();
  setTimeout(reportHit, 240);
}

function scheduleCollapse(ms) {
  clearTimeout(collapseTimer);
  collapseTimer = setTimeout(() => {
    if (panelHover || document.activeElement === ask) return;
    collapse();
  }, ms);
}

pill.addEventListener("mouseenter", expand);
pill.addEventListener("click", (e) => {
  if (e.target.closest("button")) return;
  expand();
});
pill.addEventListener("dblclick", (e) => {
  if (e.target.closest("button")) return;
  invoke("island_reset").catch(() => {});
});

panel.addEventListener("mouseenter", () => {
  panelHover = true;
  clearTimeout(collapseTimer);
});
panel.addEventListener("mouseleave", () => {
  panelHover = false;
  scheduleCollapse(280);
});
ask.addEventListener("focus", () => clearTimeout(collapseTimer));
ask.addEventListener("blur", () => {
  if (!panelHover) scheduleCollapse(200);
});
ask.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    e.preventDefault();
    ask.blur();
    collapse();
  }
});

$("askForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = ask.value.trim();
  if (!text) {
    ask.classList.remove("shake");
    void ask.offsetWidth;
    ask.classList.add("shake");
    ask.focus();
    return;
  }
  ask.value = "";
  invoke("run_text", { text, mode: null, private: null }).catch(() => {});
  ask.blur();
  scheduleCollapse(260);
});

$("openPanel").addEventListener("click", () => {
  invoke("show_panel").catch(() => {});
  ask.blur();
  collapse();
});
$("reset").addEventListener("click", () => invoke("island_reset").catch(() => {}));
$("stop").addEventListener("click", () => invoke("stop_task").catch(() => {}));
$("stop2").addEventListener("click", () => invoke("stop_task").catch(() => {}));

window.addEventListener("resize", reportHit);
ask.placeholder = tr("输入任务，回车发送…", "Type a task, Enter to send…");
$("reset").title = tr("回到顶部居中", "Reset position");
$("send").textContent = tr("发送", "Send");
$("openPanel").textContent = tr("打开主面板", "Open panel");
$("stop2").textContent = tr("停止", "Stop");

listen("island-event", (e) => {
  const ev = e.payload;
  clearTimeout(collapseTimer);
  switch (ev.kind) {
    case "started":
      busy = true;
      setState(ev.voice ? "recording" : "thinking", ev.voice ? tr("录音中", "Recording") : tr("开始", "Started"), ev.scope || "", "");
      break;
    case "voice_ended":
      setState("transcribing", tr("识别语音…", "Transcribing…"), "", keepTitle());
      break;
    case "label": {
      const state = STATES[ev.label] || "working";
      if (state === "idle") {
        busy = false;
        setState("idle", ui.label(ev.label), ev.detail || "", keepTitle());
      } else {
        setState(state, ui.label(ev.label), ev.detail || "", keepTitle());
      }
      break;
    }
    case "task":
      if (ev.title) setState(pill.dataset.state, $("state").textContent, $("detail").textContent, ev.title);
      break;
    case "say":
      setState("done", "Freefall", "", ev.text || "");
      break;
    case "command":
      setState("working", tr("执行中…", "Working…"), ev.line || "", keepTitle());
      break;
    case "confirm":
      setState(
        "waiting",
        tr("等待确认", "Waiting for approval"),
        ev.task ? tr("请在右下角授权本次任务", "Approve this task in the lower-right corner") : tr("请在右下角确认这一步", "Review this step in the lower-right corner"),
        keepTitle(),
      );
      break;
    case "confirm_closed":
      if (!ev.approved) setState("waiting", tr("已拒绝", "Declined"), "", keepTitle());
      break;
    case "note":
      if (ev.text) setState(pill.dataset.state, $("state").textContent, ev.text, keepTitle());
      break;
    case "finished":
      busy = false;
      setState(ev.ok ? "done" : "error", ev.ok ? tr("完成", "Done") : tr("未完成", "Not finished"), ui.message(ev.reason || ""), keepTitle());
      clearTimeout(collapseTimer);
      collapseTimer = setTimeout(idle, ev.ok ? 4000 : 8000);
      break;
  }
});

idle();
reportHit();
