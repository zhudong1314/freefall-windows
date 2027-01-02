//! Push to talk: the default microphone, down-mixed to mono and resampled to
//! the 24 kHz PCM16 the brain takes, in chunks of about 100 ms.

use std::collections::VecDeque;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::mpsc::{Sender, channel};
use std::sync::{Arc, Mutex};
use std::thread::JoinHandle;
use std::time::Duration;

pub const RATE: u32 = 24_000;

/// Linear-interpolating resampler from any rate to 24 kHz, mono in, kept
/// across chunks so there are no seams.
pub struct Resampler {
    from: u32,
    to: u32,
    /// Position of the next output sample, in input samples, relative to
    /// the first sample of `pending`.
    pos: f64,
    pending: Vec<f32>,
}

impl Resampler {
    pub fn new(from: u32) -> Self {
        Self::with_target(from, RATE)
    }

    pub fn with_target(from: u32, to: u32) -> Self {
        Resampler {
            from: from.max(1),
            to: to.max(1),
            pos: 0.0,
            pending: Vec::new(),
        }
    }

    pub fn push(&mut self, mono: &[f32]) -> Vec<i16> {
        self.pending.extend_from_slice(mono);
        let step = self.from as f64 / self.to as f64;
        let mut out = Vec::new();
        while self.pos + 1.0 < self.pending.len() as f64 {
            let i = self.pos.floor() as usize;
            let frac = (self.pos - i as f64) as f32;
            let s = self.pending[i] * (1.0 - frac) + self.pending[i + 1] * frac;
            out.push((s.clamp(-1.0, 1.0) * i16::MAX as f32).round() as i16);
            self.pos += step;
        }
        let used = (self.pos.floor() as usize).min(self.pending.len());
        self.pending.drain(..used);
        self.pos -= used as f64;
        out
    }
}

pub fn to_bytes(samples: &[i16]) -> Vec<u8> {
    samples.iter().flat_map(|s| s.to_le_bytes()).collect()
}

/// Average the channels of interleaved frames.
pub fn downmix(data: &[f32], channels: usize) -> Vec<f32> {
    let channels = channels.max(1);
    data.chunks(channels)
        .map(|f| f.iter().sum::<f32>() / f.len() as f32)
        .collect()
}

/// A recording in progress. Dropping it (or `stop`) closes the microphone.
pub struct Recorder {
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
}

impl Recorder {
    /// Open the default microphone; PCM16 bytes go to `out` until stopped.
    /// Returns once the stream runs, or the reason it could not open.
    pub fn start(out: Sender<Vec<u8>>) -> Result<Recorder, String> {
        let stop = Arc::new(AtomicBool::new(false));
        let (ready_tx, ready_rx) = channel::<Result<(), String>>();
        let flag = stop.clone();
        // cpal streams are not Send on every OS: the stream lives on its own thread.
        let thread = std::thread::Builder::new()
            .name("freefall-mic".into())
            .spawn(move || {
                let stream = match open(out) {
                    Ok(s) => {
                        let _ = ready_tx.send(Ok(()));
                        s
                    }
                    Err(e) => {
                        let _ = ready_tx.send(Err(e));
                        return;
                    }
                };
                while !flag.load(Ordering::Relaxed) {
                    std::thread::sleep(Duration::from_millis(20));
                }
                drop(stream);
            })
            .map_err(|e| e.to_string())?;
        match ready_rx.recv_timeout(Duration::from_secs(5)) {
            Ok(Ok(())) => Ok(Recorder {
                stop,
                thread: Some(thread),
            }),
            Ok(Err(e)) => Err(e),
            Err(_) => {
                stop.store(true, Ordering::Relaxed);
                Err("麦克风没有响应".into())
            }
        }
    }

    pub fn stop(mut self) {
        self.finish();
    }

    fn finish(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(t) = self.thread.take() {
            let _ = t.join();
        }
    }
}

impl Drop for Recorder {
    fn drop(&mut self) {
        self.finish();
    }
}

/// Plays the live model's voice: PCM16 24 kHz mono chunks pushed as they
/// stream in, resampled to the default output device. `flush` drops whatever
/// is queued, which is what a barge-in (the user talking over the reply) needs.
pub struct Player {
    stop: Arc<AtomicBool>,
    buf: Arc<Mutex<VecDeque<f32>>>,
    rs: Arc<Mutex<Resampler>>,
    level: Arc<AtomicU32>,
    thread: Option<JoinHandle<()>>,
}

impl Player {
    pub fn start() -> Result<Player, String> {
        let stop = Arc::new(AtomicBool::new(false));
        let buf = Arc::new(Mutex::new(VecDeque::<f32>::new()));
        let rs = Arc::new(Mutex::new(Resampler::with_target(RATE, RATE)));
        let level = Arc::new(AtomicU32::new(0));
        let (ready_tx, ready_rx) = channel::<Result<(), String>>();
        let (flag, b, r, lv) = (stop.clone(), buf.clone(), rs.clone(), level.clone());
        let thread = std::thread::Builder::new()
            .name("freefall-voice-out".into())
            .spawn(move || {
                let stream = match open_output(b, r, lv) {
                    Ok(s) => {
                        let _ = ready_tx.send(Ok(()));
                        s
                    }
                    Err(e) => {
                        let _ = ready_tx.send(Err(e));
                        return;
                    }
                };
                while !flag.load(Ordering::Relaxed) {
                    std::thread::sleep(Duration::from_millis(20));
                }
                drop(stream);
            })
            .map_err(|e| e.to_string())?;
        match ready_rx.recv_timeout(Duration::from_secs(5)) {
            Ok(Ok(())) => Ok(Player {
                stop,
                buf,
                rs,
                level,
                thread: Some(thread),
            }),
            Ok(Err(e)) => Err(e),
            Err(_) => {
                stop.store(true, Ordering::Relaxed);
                Err("扬声器没有响应".into())
            }
        }
    }

    /// Queue one PCM16 24 kHz mono chunk from the brain.
    pub fn push(&self, pcm: &[u8]) {
        let mono: Vec<f32> = pcm
            .chunks_exact(2)
            .map(|c| i16::from_le_bytes([c[0], c[1]]) as f32 / 32768.0)
            .collect();
        if mono.is_empty() {
            return;
        }
        let Ok(mut rs) = self.rs.lock() else { return };
        let out = rs.push(&mono);
        drop(rs);
        if let Ok(mut buf) = self.buf.lock() {
            buf.extend(out.into_iter().map(|s| s as f32 / 32768.0));
            const MAX: usize = 24_000 * 20;
            while buf.len() > MAX {
                buf.pop_front();
            }
        }
    }

    /// Drop what is queued: the user interrupted the reply.
    pub fn flush(&self) {
        if let Ok(mut buf) = self.buf.lock() {
            buf.clear();
        }
        self.level.store(0f32.to_bits(), Ordering::Relaxed);
    }

    /// Loudness of the voice playing now, 0..1 (for the island waveform).
    pub fn level(&self) -> f32 {
        f32::from_bits(self.level.load(Ordering::Relaxed))
    }

    pub fn stop(mut self) {
        self.finish();
    }

    fn finish(&mut self) {
        self.flush();
        self.stop.store(true, Ordering::Relaxed);
        if let Some(t) = self.thread.take() {
            let _ = t.join();
        }
    }
}

impl Drop for Player {
    fn drop(&mut self) {
        self.finish();
    }
}

fn open_output(
    buf: Arc<Mutex<VecDeque<f32>>>,
    rs: Arc<Mutex<Resampler>>,
    level: Arc<AtomicU32>,
) -> Result<cpal::Stream, String> {
    use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
    let host = cpal::default_host();
    let device = host.default_output_device().ok_or("没有找到扬声器")?;
    let config = device.default_output_config().map_err(|e| format!("扬声器: {e}"))?;
    let channels = config.channels() as usize;
    let rate = config.sample_rate().0;
    if let Ok(mut r) = rs.lock() {
        *r = Resampler::with_target(RATE, rate);
    }
    let format = config.sample_format();
    let stream_config: cpal::StreamConfig = config.into();
    let feed = move |out: &mut [f32]| {
        let mut queue = buf.lock().unwrap_or_else(|e| e.into_inner());
        let mut sum = 0f32;
        for frame in out.chunks_mut(channels.max(1)) {
            let s = queue.pop_front().unwrap_or(0.0);
            sum += s * s;
            for v in frame.iter_mut() {
                *v = s;
            }
        }
        let rms = (sum / out.len().max(1) as f32).sqrt();
        let prev = f32::from_bits(level.load(Ordering::Relaxed));
        let next = if rms > 0.001 { rms.min(1.0) } else { prev * 0.6 };
        level.store(next.to_bits(), Ordering::Relaxed);
    };
    let err = |e: cpal::StreamError| eprintln!("speaker: {e}");
    let stream = match format {
        cpal::SampleFormat::F32 => device.build_output_stream(
            &stream_config,
            move |d: &mut [f32], _: &_| feed(d),
            err,
            None,
        ),
        cpal::SampleFormat::I16 => device.build_output_stream(
            &stream_config,
            move |d: &mut [i16], _: &_| {
                let mut tmp = vec![0f32; d.len()];
                feed(&mut tmp);
                for (o, s) in d.iter_mut().zip(tmp) {
                    *o = (s.clamp(-1.0, 1.0) * i16::MAX as f32).round() as i16;
                }
            },
            err,
            None,
        ),
        cpal::SampleFormat::U16 => device.build_output_stream(
            &stream_config,
            move |d: &mut [u16], _: &_| {
                let mut tmp = vec![0f32; d.len()];
                feed(&mut tmp);
                for (o, s) in d.iter_mut().zip(tmp) {
                    *o = ((s.clamp(-1.0, 1.0) * 0.5 + 0.5) * u16::MAX as f32).round() as u16;
                }
            },
            err,
            None,
        ),
        other => return Err(format!("扬声器格式 {other:?} 暂不支持")),
    }
    .map_err(|e| format!("打开扬声器失败: {e}"))?;
    stream.play().map_err(|e| format!("打开扬声器失败: {e}"))?;
    Ok(stream)
}

fn open(out: Sender<Vec<u8>>) -> Result<cpal::Stream, String> {
    use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
    let host = cpal::default_host();
    let device = host
        .default_input_device()
        .ok_or("没有找到麦克风（Windows 设置 > 隐私和安全性 > 麦克风 里允许桌面应用使用）")?;
    let config = device.default_input_config().map_err(|e| format!("麦克风: {e}"))?;
    let channels = config.channels() as usize;
    let rate = config.sample_rate().0;
    let format = config.sample_format();
    let stream_config: cpal::StreamConfig = config.into();
    let state = Arc::new(Mutex::new((Resampler::new(rate), Vec::<i16>::new())));
    // ~100 ms per chunk sent to the brain.
    const CHUNK: usize = (RATE / 10) as usize;
    let feed = move |mono: Vec<f32>| {
        let Ok(mut st) = state.lock() else { return };
        let (rs, buf) = &mut *st;
        let samples = rs.push(&mono);
        buf.extend(samples);
        while buf.len() >= CHUNK {
            let chunk: Vec<i16> = buf.drain(..CHUNK).collect();
            let _ = out.send(to_bytes(&chunk));
        }
    };
    let err = |e: cpal::StreamError| eprintln!("microphone: {e}");
    let stream = match format {
        cpal::SampleFormat::F32 => device.build_input_stream(
            &stream_config,
            move |d: &[f32], _: &_| feed(downmix(d, channels)),
            err,
            None,
        ),
        cpal::SampleFormat::I16 => device.build_input_stream(
            &stream_config,
            move |d: &[i16], _: &_| {
                let f: Vec<f32> = d.iter().map(|s| *s as f32 / 32768.0).collect();
                feed(downmix(&f, channels))
            },
            err,
            None,
        ),
        cpal::SampleFormat::U16 => device.build_input_stream(
            &stream_config,
            move |d: &[u16], _: &_| {
                let f: Vec<f32> = d.iter().map(|s| (*s as f32 - 32768.0) / 32768.0).collect();
                feed(downmix(&f, channels))
            },
            err,
            None,
        ),
        other => return Err(format!("麦克风格式 {other:?} 暂不支持")),
    }
    .map_err(|e| format!("打开麦克风失败: {e}"))?;
    stream.play().map_err(|e| format!("打开麦克风失败: {e}"))?;
    Ok(stream)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn resamples_48k_to_24k_without_seams() {
        let tone: Vec<f32> = (0..4800).map(|i| ((i as f32) * 0.01).sin() * 0.5).collect();
        let mut whole = Resampler::new(48_000);
        let all = whole.push(&tone);
        let mut parts = Resampler::new(48_000);
        let mut split = Vec::new();
        for c in tone.chunks(333) {
            split.extend(parts.push(c));
        }
        assert_eq!(all, split, "chunking changes nothing");
        assert!((all.len() as i64 - 2400).abs() <= 1, "{}", all.len());
    }

    #[test]
    fn upsamples_16k_and_downmixes() {
        let mut r = Resampler::new(16_000);
        let out = r.push(&vec![0.25; 1600]);
        assert!((out.len() as i64 - 2400).abs() <= 2, "{}", out.len());
        assert!(out.iter().all(|s| (*s - 8192).abs() <= 1));
        assert_eq!(downmix(&[1.0, 0.0, 0.5, 0.5], 2), vec![0.5, 0.5]);
        assert_eq!(to_bytes(&[1, -1]), vec![1, 0, 255, 255]);
    }
}
