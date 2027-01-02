//! Realtime voice (Live): one persistent brain session that streams the
//! microphone continuously, shows live transcripts, plays the model's voice
//! and lets the user interrupt by speaking or with Stop. The brain's Live
//! engine does the listening, seeing and acting; "local" runs always-on
//! listening with this computer's speech-to-text instead of a cloud model.

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::{Receiver, Sender, channel};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use freefall_client_core::protocol::{BrainEvent, Mode, Speaker};
use freefall_client_core::privacy::CaptureScope;
use freefall_client_core::session::{Client, ClientConfig};
use freefall_client_core::transport::WsTransport;
use serde::Serialize;

use crate::agent::{Approval, BackendFactory, ConfirmInbox, Emit, OverlayShape, TaskOptions, UiEvent};
use crate::voice::{Player, Recorder};

/// What the realtime session tells the UI.
#[derive(Serialize, Debug, Clone, PartialEq)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum LiveUi {
    State { on: bool, provider: Option<String>, error: Option<String> },
    Transcript { role: String, text: String, #[serde(rename = "final")] is_final: bool },
    Activity { who: String, active: bool, interrupted: bool },
    Level { mic: f32, voice: f32 },
    Note { text: String },
}

pub type LiveEmit = Arc<dyn Fn(LiveUi) + Send + Sync>;

struct LiveJob {
    provider: Option<String>,
    speak: bool,
    opts: TaskOptions,
}

/// The UI's handle on the realtime session.
pub struct Realtime {
    jobs: Sender<LiveJob>,
    stop: Arc<AtomicBool>,
    interrupt: Arc<AtomicBool>,
    active: Arc<AtomicBool>,
    confirms: Sender<(String, Approval)>,
    active_provider: Arc<Mutex<Option<String>>>,
}

impl Realtime {
    pub fn spawn(emit: Emit, live: LiveEmit, backends: BackendFactory) -> Realtime {
        let (jobs_tx, jobs_rx) = channel::<LiveJob>();
        let (confirm_tx, confirm_rx) = channel::<(String, Approval)>();
        let confirm_rx = Arc::new(Mutex::new(confirm_rx));
        let stop = Arc::new(AtomicBool::new(false));
        let interrupt = Arc::new(AtomicBool::new(false));
        let active = Arc::new(AtomicBool::new(false));
        let provider = Arc::new(Mutex::new(None::<String>));
        let (s, i, a, p) = (stop.clone(), interrupt.clone(), active.clone(), provider.clone());
        std::thread::Builder::new()
            .name("freefall-live".into())
            .spawn(move || {
                for job in jobs_rx {
                    if let Ok(mut slot) = p.lock() {
                        *slot = job.provider.clone();
                    }
                    let result = run_live(job, &emit, &live, &backends, &s, &i, &confirm_rx);
                    if let Ok(mut slot) = p.lock() {
                        *slot = None;
                    }
                    a.store(false, Ordering::SeqCst);
                    let (on, error) = match result {
                        Ok(()) => (false, None),
                        Err(e) => (false, Some(e)),
                    };
                    live(LiveUi::State { on, provider: None, error });
                }
            })
            .expect("live thread");
        Realtime {
            jobs: jobs_tx,
            stop,
            interrupt,
            active,
            confirms: confirm_tx,
            active_provider: provider,
        }
    }

    pub fn active(&self) -> bool {
        self.active.load(Ordering::SeqCst)
    }

    pub fn provider(&self) -> Option<String> {
        self.active_provider.lock().ok().and_then(|p| p.clone())
    }

    pub fn start(&self, provider: Option<String>, speak: bool, opts: TaskOptions) -> Result<(), String> {
        if self.active.swap(true, Ordering::SeqCst) {
            return Err("实时语音已经开启".into());
        }
        self.stop.store(false, Ordering::SeqCst);
        self.interrupt.store(false, Ordering::SeqCst);
        self.jobs
            .send(LiveJob { provider, speak, opts })
            .map_err(|_| {
                self.active.store(false, Ordering::SeqCst);
                "实时语音已停止".to_string()
            })
    }

    /// End the realtime session (the microphone stops and the socket closes).
    pub fn stop(&self) {
        self.stop.store(true, Ordering::SeqCst);
    }

    /// Stop what the session is doing right now and keep listening.
    pub fn interrupt(&self) {
        self.interrupt.store(true, Ordering::SeqCst);
    }

    pub fn answer(&self, confirm_id: String, approved: Approval) {
        let _ = self.confirms.send((confirm_id, approved));
    }
}

fn rms(pcm: &[u8]) -> f32 {
    let mut sum = 0f64;
    let mut n = 0usize;
    for c in pcm.chunks_exact(2) {
        let s = i16::from_le_bytes([c[0], c[1]]) as f64 / 32768.0;
        sum += s * s;
        n += 1;
    }
    if n == 0 {
        0.0
    } else {
        ((sum / n as f64).sqrt() as f32).min(1.0)
    }
}

fn run_live(
    job: LiveJob,
    emit: &Emit,
    live: &LiveEmit,
    factory: &BackendFactory,
    stop: &Arc<AtomicBool>,
    interrupt: &Arc<AtomicBool>,
    confirms: &Arc<Mutex<Receiver<(String, Approval)>>>,
) -> Result<(), String> {
    let LiveJob { provider, speak, opts } = job;
    stop.store(false, Ordering::SeqCst);
    interrupt.store(false, Ordering::SeqCst);
    if opts.mode == Mode::Background && opts.private.is_none() {
        return Err("后台模式只能操作一个应用：先在“共享范围”里选一个应用".into());
    }
    if opts.mode == Mode::Drive && !opts.drive_consent {
        return Err("接管模式需要先在设置里阅读并同意说明".into());
    }
    let prepared = factory(&opts)?;
    let mut cfg = ClientConfig::new(crate::CLIENT_NAME);
    cfg.mode = opts.mode;
    cfg.drive_consent = opts.drive_consent && opts.mode == Mode::Drive;
    cfg.owner_token = opts.owner_token.clone();
    cfg.live = true;
    cfg.confirmations = Some(opts.approval == "stepwise");
    match &opts.private {
        Some(name) => {
            let Some(binding) = prepared.binding else {
                return Err(format!("找不到正在运行的 {name}"));
            };
            cfg.scope = CaptureScope::Private {
                display: prepared.display,
                binding,
                name: name.clone(),
            };
        }
        None => {}
    }
    let t = WsTransport::connect(&opts.brain_url, Duration::from_secs(5))?;
    let mut c = Client::new(cfg, t, prepared.backends);
    let _keep = prepared.keep;
    if let Some(m) = prepared.monitor {
        c.set_user_monitor(m);
    }
    let full_access = opts.approval == "full";
    let inbox = ConfirmInbox(confirms.clone());
    {
        let emit = emit.clone();
        let stop = stop.clone();
        c.set_confirmer(Box::new(move |r| {
            if full_access {
                return true;
            }
            inbox.ask(&emit, 0, false, r.summary.clone(), r.countdown_s, || stop.load(Ordering::SeqCst))
                == Approval::Allow
        }));
    }
    {
        let emit = emit.clone();
        c.set_observer(Box::new(move |o| {
            let shape: OverlayShape = o.into();
            emit(UiEvent::Overlay { id: 0, shape });
        }));
    }
    let player = Arc::new(Mutex::new(if provider.as_deref() == Some("local") {
        None // local listening has no voice output: do not open the speaker
    } else {
        Player::start().ok()
    }));
    {
        let player = player.clone();
        c.set_voice_handler(Box::new(move |pcm| {
            if let Ok(p) = player.lock()
                && let Some(p) = p.as_ref()
            {
                p.push(pcm);
            }
        }));
    }
    let (tx, rx) = channel::<Vec<u8>>();
    let recorder = Recorder::start(tx)?;
    c.start(Duration::from_secs(10))?;
    c.poll_user()?;
    if stop.load(Ordering::SeqCst) {
        return Ok(());
    }
    c.start_live(provider.as_deref(), speak)?;
    let mut live_on = false;
    let mut frames = Instant::now();
    let mut level_at = Instant::now();
    let mut mic_level = 0f32;
    let mut outcome: Result<(), String> = Ok(());
    loop {
        if stop.load(Ordering::SeqCst) {
            let _ = c.stop_live();
            // Give the brain a moment to answer live.state on=false.
            let until = Instant::now() + Duration::from_millis(400);
            while Instant::now() < until {
                if let Ok(Some(BrainEvent::LiveState(s))) = c.pump(Duration::from_millis(40)) {
                    live(LiveUi::State { on: s.on, provider: s.provider, error: s.error });
                    if !s.on {
                        break;
                    }
                }
            }
            break;
        }
        if interrupt.swap(false, Ordering::SeqCst) {
            let _ = c.interrupt();
            if let Ok(p) = player.lock()
                && let Some(p) = p.as_ref()
            {
                p.flush();
            }
        }
        while let Ok(chunk) = rx.try_recv() {
            let l = rms(&chunk);
            mic_level = if l > mic_level { l } else { mic_level * 0.7 + l * 0.3 };
            if live_on {
                if let Err(e) = c.send_audio(&chunk) {
                    outcome = Err(e);
                    break;
                }
            }
        }
        if outcome.is_err() {
            break;
        }
        c.poll_user()?;
        if c.stopped() {
            break;
        }
        match c.pump(Duration::from_millis(30)) {
            Ok(Some(BrainEvent::LiveState(s))) => {
                live_on = s.on;
                live(LiveUi::State { on: s.on, provider: s.provider.clone(), error: s.error.clone() });
                if !s.on {
                    break;
                }
            }
            Ok(Some(BrainEvent::LiveTranscript(t))) => live(LiveUi::Transcript {
                role: match t.role {
                    Speaker::User => "user".into(),
                    Speaker::Agent => "agent".into(),
                },
                text: t.text,
                is_final: t.is_final.unwrap_or(false),
            }),
            Ok(Some(BrainEvent::LiveActivity(a))) => {
                if a.who == Speaker::Agent && (!a.active || a.interrupted == Some(true))
                    && let Ok(p) = player.lock()
                    && let Some(p) = p.as_ref()
                {
                    p.flush();
                }
                live(LiveUi::Activity {
                    who: match a.who {
                        Speaker::User => "user".into(),
                        Speaker::Agent => "agent".into(),
                    },
                    active: a.active,
                    interrupted: a.interrupted.unwrap_or(false),
                });
            }
            Ok(Some(BrainEvent::Say(s))) => emit(UiEvent::Say { id: 0, text: s.text }),
            Ok(Some(BrainEvent::Commands(_))) => live(LiveUi::Activity {
                who: "agent".into(),
                active: true,
                interrupted: false,
            }),
            Ok(Some(BrainEvent::TaskUpdated(t))) => {
                let active = !matches!(t.state.as_str(), "done" | "stopped" | "failed");
                live(LiveUi::Activity { who: "agent".into(), active, interrupted: false });
            }
            Ok(Some(BrainEvent::Error(e))) => {
                // One note only: the live note already reaches the panel and
                // the island; a second UiEvent::Note showed it twice.
                live(LiveUi::Note { text: format!("{}: {}", e.code, e.message) });
            }
            Ok(Some(_)) | Ok(None) => {}
            Err(e) => {
                outcome = Err(e);
                break;
            }
        }
        if live_on && frames.elapsed() >= Duration::from_secs(1) {
            let _ = c.capture_once();
            frames = Instant::now();
        }
        if level_at.elapsed() >= Duration::from_millis(60) {
            let voice = player
                .lock()
                .ok()
                .and_then(|p| p.as_ref().map(|p| p.level()))
                .unwrap_or(0.0);
            live(LiveUi::Level { mic: mic_level, voice });
            level_at = Instant::now();
            mic_level *= 0.8;
        }
    }
    drop(recorder);
    if let Ok(mut p) = player.lock()
        && let Some(p) = p.take()
    {
        p.stop();
    }
    if live_on {
        let _ = c.stop_live();
    }
    outcome
}
