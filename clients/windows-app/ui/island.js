// The status island: a pure-black pill that morphs between tiers like
// Skydive's island (idle capsule -> live caption/waveform pill -> approval
// pill -> expanded card). Hover expands it; outside its visible pill/panel
// the window stays click-through, which the Rust side toggles from the rect
// reported here.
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
let idleTimer = null;
let thinkTimer = null;
let startedAt = 0;
let stateName = "idle";
let detailText = "";
let titleText = "";
let confirming = null;
const live = { on: false, provider: null, user: "", agent: "", userActive: false, agentActive: false, mic: 0, voice: 0 };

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

function providerLabel(p) {
  if (!p || p === "local") return tr("本地实时", "Local live");
  if (p.startsWith("gemini")) return "Gemini Live";
  if (p.startsWith("openai")) return "OpenAI Realtime";
  return p;
}

function applyTier() {
  let tier = 1;
  if (confirming) tier = 3;
  else if (live.on) tier = 2;
  else if (busy) tier = ["recording", "transcribing", "thinking", "working", "speaking"].includes(stateName) ? 2 : 3;
  else if (["done", "error", "waiting"].includes(stateName)) tier = 3;
  pill.classList.remove("tier-1", "tier-2", "tier-3");
  pill.classList.add("tier-" + tier);
  pill.classList.toggle("live", live.on);
  panel.classList.toggle("live", live.on);
  renderCaptions();
  reportHit();
  setTimeout(reportHit, 360);
}

function renderCaptions() {
  let cap = "";
  if (confirming) cap = confirming.summary || "";
  else if (live.on) cap = live.agent || live.user || "";
  else if (titleText) cap = titleText;
  else if (["waiting", "done", "error"].includes(stateName)) cap = detailText;
  $("caption").textContent = cap;
  $("caption").classList.toggle("hidden", !cap);
  pill.classList.toggle("has-caption", !!cap);

  $("tUser").textContent = live.user;
  $("tUserRow").classList.toggle("hidden", !live.user);
  $("tAgent").textContent = live.agent;
  $("tAgentRow").classList.toggle("hidden", !live.agent);
  $("pTitle").textContent = titleText;
  $("pTitle").classList.toggle("hidden", !titleText);

  $("confirmText").textContent = confirming ? confirming.summary : "";
  $("panelConfirm").classList.toggle("hidden", !confirming);
  $("pillConfirm").classList.toggle("hidden", !confirming);
}

function renderLiveUi() {
  $("liveBadge").classList.toggle("hidden", !live.on);
  $("liveBtn").classList.toggle("live-on", live.on);
  $("liveBtn").textContent = live.on ? tr("关闭实时", "Stop live") : tr("实时语音", "Live voice");
  $("liveBtn").title = live.on ? providerLabel(live.provider) : "";
  const active = busy || live.on;
  $("stop").classList.toggle("hidden", !active);
  $("stop2").classList.toggle("hidden", !active);
  paintWave();
}

function paintWave() {
  const lvl = live.on ? Math.max(live.mic || 0, live.voice || 0) : 0;
  const v = Math.min(1, Math.max(0.05, lvl * 3.4));
  const anim = !live.on && stateName === "recording";
  for (const w of document.querySelectorAll(".wave")) {
    w.style.setProperty("--lvl", live.on ? v.toFixed(2) : ".3");
    w.classList.toggle("anim", anim);
  }
}

function think() {
  setState("thinking", tr("思考中…", "Thinking…"), "", keepTitle());
  clearTimeout(thinkTimer);
  thinkTimer = setTimeout(() => {
    if (live.on && stateName === "thinking") setState("listening", tr("正在聆听…", "Listening…"), "", keepTitle());
  }, 6000);
}

function setState(state, label, detail, title) {
  stateName = state;
  if (state !== "thinking") clearTimeout(thinkTimer);
  if (detail !== undefined) detailText = detail || "";
  if (title !== undefined) titleText = title || "";
  if (state !== "idle" && !startedAt) startedAt = Date.now();
  pill.dataset.state = state;
  panel.dataset.state = state;
  $("state").textContent = label || "";
  $("detail").textContent = detailText;
  $("pState").textContent = label || "";
  $("pDetail").textContent = detailText;
  renderLiveUi();
  applyTier();
}

function idle() {
  busy = false;
  startedAt = 0;
  if (live.on) {
    setState("listening", tr("正在聆听…", "Listening…"), "", "");
  } else {
    setState("idle", tr("待命", "Ready"), "", "");
  }
}

function keepTitle(title) {
  return title === undefined ? titleText : title;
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
  setTimeout(reportHit, 300);
}

function collapse() {
  if (!expanded) return;
  expanded = false;
  panelHover = false;
  panel.classList.remove("open");
  pill.classList.remove("hidden");
  requestAnimationFrame(() => requestAnimationFrame(() => pill.classList.remove("leaving")));
  hidePanelTimer = setTimeout(() => panel.classList.add("hidden"), 220);
  reportHit();
  setTimeout(reportHit, 260);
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
$("liveBtn").addEventListener("click", toggleLive);

function answerConfirm(choice) {
  if (!confirming) return;
  const id = confirming.id;
  confirming = null;
  invoke("answer_confirm", { confirmId: id, choice }).catch(() => {});
  renderCaptions();
  applyTier();
}
for (const [id, choice] of [["allowBtn", "allow"], ["pillAllow", "allow"], ["denyBtn", "deny"], ["pillDeny", "deny"]]) {
  $(id).addEventListener("click", () => answerConfirm(choice));
}

async function toggleLive() {
  try {
    const on = await invoke("realtime_toggle");
    if (on) {
      live.on = true;
      if (!startedAt) startedAt = Date.now();
      renderLiveUi();
      setState("listening", tr("正在聆听…", "Listening…"), "", "");
    } else {
      live.on = false;
      live.user = "";
      live.agent = "";
      startedAt = 0;
      renderLiveUi();
      setState("idle", tr("待命", "Ready"), "", "");
    }
  } catch (e) {
    setState("error", tr("实时语音", "Live voice"), ui.message(String(e)), keepTitle());
  }
}

listen("live", (e) => {
  const ev = e.payload;
  clearTimeout(idleTimer);
  switch (ev.kind) {
    case "state":
      live.on = !!ev.on;
      live.provider = ev.provider || null;
      if (live.on) {
        if (!startedAt) startedAt = Date.now();
        if (ev.error) {
          live.on = false;
          setState("error", tr("实时语音", "Live voice"), ui.message(ev.error), keepTitle());
        } else {
          setState("listening", tr("正在聆听…", "Listening…"), "", "");
        }
      } else {
        live.user = "";
        live.agent = "";
        startedAt = 0;
        if (ev.error) setState("error", tr("实时语音", "Live voice"), ui.message(ev.error), keepTitle());
        else setState("idle", tr("待命", "Ready"), "", "");
      }
      break;
    case "transcript":
      if (ev.role === "user") {
        live.user = ev.text || "";
        if (ev.final) think();
        else setState("listening", tr("正在听…", "Listening to you…"), "", keepTitle());
      } else {
        live.agent = ev.text || "";
        setState(live.agentActive ? "speaking" : "working", "Freefall", tr("正在回答…", "Speaking…"), keepTitle());
      }
      break;
    case "activity":
      if (ev.who === "user") {
        live.userActive = !!ev.active;
        if (ev.active) setState("listening", tr("正在听…", "Listening to you…"), "", keepTitle());
        else if (!ev.interrupted) think();
      } else {
        live.agentActive = !!ev.active;
        if (ev.interrupted || !ev.active) {
          if (ev.interrupted) live.agent = "";
          setState("listening", ev.interrupted ? tr("已打断 · 继续聆听…", "Interrupted · listening…") : tr("正在聆听…", "Listening…"), "", keepTitle());
        } else {
          setState("speaking", "Freefall", tr("正在回答…", "Speaking…"), keepTitle());
        }
      }
      break;
    case "level":
      live.mic = ev.mic || 0;
      live.voice = ev.voice || 0;
      paintWave();
      break;
    case "note":
      if (ev.text) setState(stateName, $("state").textContent, ev.text, keepTitle());
      break;
  }
});

listen("island-event", (e) => {
  const ev = e.payload;
  clearTimeout(collapseTimer);
  switch (ev.kind) {
    case "started":
      busy = true;
      startedAt = Date.now();
      if (!live.on) setState(ev.voice ? "recording" : "thinking", ev.voice ? tr("录音中", "Recording") : tr("开始", "Started"), ev.scope || "", "");
      break;
    case "voice_ended":
      if (!live.on) setState("transcribing", tr("识别语音…", "Transcribing…"), "", keepTitle());
      break;
    case "label": {
      if (live.on) break;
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
      if (ev.title) setState(pill.dataset.state, $("state").textContent, detailText, ev.title);
      break;
    case "say":
      if (live.on) {
        live.agent = ev.text || "";
        renderCaptions();
      } else {
        setState("done", "Freefall", "", ev.text || "");
      }
      break;
    case "command":
      if (live.on) setState("working", tr("执行中…", "Working…"), ev.line || "", keepTitle());
      else setState("working", tr("执行中…", "Working…"), ev.line || "", keepTitle());
      break;
    case "confirm":
      confirming = { id: ev.confirm_id, summary: ev.summary || "", task: !!ev.task };
      setState(
        "waiting",
        tr("等待确认", "Waiting for approval"),
        ev.task ? tr("请确认本次任务", "Approve this task") : tr("请确认这一步", "Review this step"),
        keepTitle(),
      );
      break;
    case "confirm_closed":
      confirming = null;
      renderCaptions();
      if (!ev.approved) setState("waiting", tr("已拒绝", "Declined"), "", keepTitle());
      applyTier();
      break;
    case "note":
      if (ev.text) setState(stateName, $("state").textContent, ev.text, keepTitle());
      break;
    case "finished":
      busy = false;
      if (live.on) {
        setState("listening", tr("正在聆听…", "Listening…"), ev.ok ? tr("完成", "Done") : ui.message(ev.reason || ""), keepTitle());
        idleTimer = setTimeout(() => {
          if (live.on) setState("listening", tr("正在聆听…", "Listening…"), "", keepTitle());
        }, 3000);
      } else {
        setState(ev.ok ? "done" : "error", ev.ok ? tr("完成", "Done") : tr("未完成", "Not finished"), ui.message(ev.reason || ""), keepTitle());
        idleTimer = setTimeout(idle, ev.ok ? 4000 : 8000);
      }
      break;
  }
});

setInterval(() => {
  const show = (busy || live.on) && startedAt;
  const text = show ? `${Math.floor((Date.now() - startedAt) / 60000)}:${String(Math.floor((Date.now() - startedAt) / 1000) % 60).padStart(2, "0")}` : "";
  for (const id of ["timer", "pTimer"]) {
    $(id).textContent = text;
    $(id).classList.toggle("hidden", !text);
  }
}, 500);

window.addEventListener("resize", reportHit);
idle();
invoke("realtime_status")
  .then((s) => {
    if (s?.on) {
      live.on = true;
      live.provider = s.provider || null;
      startedAt = Date.now();
      setState("listening", tr("正在聆听…", "Listening…"), "", "");
    }
  })
  .catch(() => {});
reportHit();
