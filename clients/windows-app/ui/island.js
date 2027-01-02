// The status island: a small top-center pill that mirrors the running task
// (state, current step, task title, a Stop button) and never takes focus.
"use strict";

const { invoke } = window.__TAURI__.core;
const { listen } = window.__TAURI__.event;
ui.follow();
const tr = ui.t;
const $ = (id) => document.getElementById(id);
let busy = false;
let collapse = null;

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

function setState(state, label, detail, title) {
  $("island").dataset.state = state;
  $("state").textContent = label || "";
  $("detail").textContent = detail || "";
  if (title !== undefined) {
    $("title").textContent = title;
    $("title").classList.toggle("hidden", !title);
  }
  $("stop").classList.toggle("hidden", !busy);
}

function idle() {
  busy = false;
  setState("idle", tr("待命", "Ready"), "", "");
}

function keepTitle(title) {
  return title === undefined ? $("title").textContent : title;
}

listen("island-event", (e) => {
  const ev = e.payload;
  clearTimeout(collapse);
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
      if (ev.title) setState($("island").dataset.state, $("state").textContent, $("detail").textContent, ev.title);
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
      if (ev.text) $("detail").textContent = ev.text;
      break;
    case "finished":
      busy = false;
      setState(ev.ok ? "done" : "error", ev.ok ? tr("完成", "Done") : tr("未完成", "Not finished"), ui.message(ev.reason || ""), keepTitle());
      collapse = setTimeout(idle, ev.ok ? 4000 : 8000);
      break;
  }
});

$("stop").onclick = () => {
  invoke("stop_task").catch(() => {});
};
idle();
