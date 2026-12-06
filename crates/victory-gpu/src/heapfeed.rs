//! The title's graphics heap as one buffer in the card's memory, fed from
//! title memory at the moments the title states a range of it written.
//!
//! Ported from larp (`crates/larp-gpu/src/heapfeed.rs`, GPL-3.0-or-later,
//! with `gamingwithhomie/larp` `#1256` `trim_uploads`).
//!
//! Title memory stays what the title reads and writes. The heap's title
//! buffer (the title's resource over its transient pool, frame heaps and
//! pools) gets one buffer in the card's memory (`Shadow::fed_copy`), which
//! shaders bind and which is the layer's only copy of it. Its whole range
//! goes up once when it is made ([`fill`]). After that, the title-side
//! hooks call [`written`] with each range the title announces: the bytes
//! are copied into upload memory at once under the feed lock and queued for
//! the dedicated copy queue ahead of the next host submission
//! (`Host::copy_send` / `Host::behind_copies`).

use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex, OnceLock};

use windows::Win32::Graphics::Direct3D12::ID3D12Resource;

use crate::host::{CopyClass, CopyUp};
use crate::shadow::Shadow;
use crate::staging::{Made, Piece, Staging, Want};

/// What the title's announcement was (for per-frame upload counters).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Event {
    /// A cache write-back of cached heap memory.
    WriteBack,
    /// The frame heaps' flip: what was allocated after the write-back job.
    Flip,
    /// A transient page released.
    TransientRelease,
    /// A kept transient page at a kick, up to its cursor.
    TransientKick,
    /// A transient page its context retired and still holds, at the enqueue
    /// of lists that read it.
    TransientRetired,
    /// The material constants pool.
    Material,
    /// The record pool.
    RecordPool,
    /// The instance lists a view's finish job fills (frame heap 5).
    InstanceLists,
    /// A write of the layer's own into title memory ([`layer_wrote`]).
    Layer,
}

const EVENTS: usize = 9;

/// A named part of the heap's title memory `[from, to)`, reported at flips.
#[derive(Clone, Copy, Debug)]
pub struct Region {
    pub name: &'static str,
    pub from: usize,
    pub to: usize,
}

static HOOKED: AtomicBool = AtomicBool::new(false);
static NOT_FED: AtomicBool = AtomicBool::new(false);

/// Whether the fed graphics heap is enabled (`VICTORY_HEAP_FEED=0` disables it).
pub fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("VICTORY_HEAP_FEED").is_none_or(|v| v != "0"))
}

/// Marks the title-side `heap_events` detours as all installed.
pub fn hooked() {
    HOOKED.store(true, Ordering::Relaxed);
}

/// Whether the heap is enabled, hooked, and still active.
pub fn on() -> bool {
    enabled() && HOOKED.load(Ordering::Relaxed) && !NOT_FED.load(Ordering::Acquire)
}

/// Whether `[start, start + len)` of the graphics heap can be fed.
pub(crate) fn feeding(start: u64, len: u64) -> bool {
    if !enabled() || NOT_FED.load(Ordering::Acquire) {
        return false;
    }
    if made() {
        return true;
    }
    if !HOOKED.load(Ordering::Relaxed) {
        refused(
            start,
            len,
            "the heap events' hooks, the title's statements that a range of the heap is written, are not all in for this build",
        );
        return false;
    }
    true
}

/// Permanently disables feeding for this run and logs why once.
pub(crate) fn refused(start: u64, len: u64, why: &str) {
    if !NOT_FED.swap(true, Ordering::AcqRel) {
        tracing::warn!(
            "the title's graphics heap {start:#x}+{len:#x} is not fed, its buffers have host copies of their own: {why}"
        );
    }
}

/// Whether the fed heap card buffer has been created ([`fill`]).
pub(crate) fn made() -> bool {
    RANGE[1].load(Ordering::Acquire) != 0
}

/// Notes once that a buffer in the graphics heap fell outside the main fed range.
pub(crate) fn beside(start: u64, len: u64) {
    static SAID: std::sync::Once = std::sync::Once::new();
    SAID.call_once(|| {
        tracing::warn!(
            "the title's graphics heap: a title buffer {start:#x}+{len:#x} outside the fed heap's range has a host copy of its own (said once)"
        );
    });
}

struct Queued {
    buffer: ID3D12Resource,
    offset: u64,
    arena: Option<usize>,
    at: u64,
    len: u64,
}

struct Heap {
    start: usize,
    end: usize,
    shadow: Arc<Shadow>,
}

struct Feed {
    heap: Option<Heap>,
    queued: Vec<Queued>,
    staging: Staging,
    cards_own: Vec<(usize, usize)>,
}

static FEED: Mutex<Feed> = Mutex::new(Feed {
    heap: None,
    queued: Vec::new(),
    staging: Staging::new("upload memory of the fed graphics heap", uploads_made),
    cards_own: Vec::new(),
});

fn feed() -> std::sync::MutexGuard<'static, Feed> {
    FEED.lock().unwrap_or_else(|e| e.into_inner())
}

static RANGE: [AtomicU64; 2] = [const { AtomicU64::new(0) }; 2];
static FED: OnceLock<Arc<Shadow>> = OnceLock::new();
static QUEUED: AtomicBool = AtomicBool::new(false);
static TRANSIENT: [AtomicU64; 2] = [const { AtomicU64::new(0) }; 2];

static COUNTS: [AtomicU64; 2 * EVENTS + 6] = [const { AtomicU64::new(0) }; 2 * EVENTS + 6];
const REFUSED: usize = 2 * EVENTS;
const DROPPED: usize = 2 * EVENTS + 2;
const FAULTED: usize = 2 * EVENTS + 4;
const HELD_US: usize = 2 * EVENTS + 5;

fn count(at: usize, n: u64) {
    COUNTS[at].fetch_add(n, Ordering::Relaxed);
}

static MADE: [AtomicU64; 4] = [const { AtomicU64::new(0) }; 4];

fn uploads_made(arena: bool, bytes: u64) {
    let i = usize::from(!arena);
    MADE[i].fetch_add(1, Ordering::Relaxed);
    MADE[2 + i].fetch_add(bytes, Ordering::Relaxed);
}

fn take(src: usize, dst: *mut u8, len: usize) {
    crate::watch::materialize(src, len);
    // SAFETY: `dst` points to `len` writable bytes of upload memory (not title memory).
    if crate::safecopy::on() && unsafe { crate::safecopy::copy(dst, src as *const u8, len) } {
        return;
    }
    count(FAULTED, 1);
    // SAFETY: `dst` is mapped upload memory of `len` bytes, written only under `FEED`.
    let into = unsafe { std::slice::from_raw_parts_mut(dst, len) };
    if !crate::host::read_title(src as *const u8, into) {
        into.fill(0);
    }
}

impl Feed {
    fn queue(&mut self, start: usize, from: usize, to: usize, made: &mut Option<Made>) -> Result<(), Want> {
        let len = (to - from) as u64;
        let Piece { buffer, offset, data, arena } = self.staging.cut_from(len, made)?;
        take(from, data, to - from);
        self.queued.push(Queued {
            buffer,
            offset,
            arena,
            at: (from - start) as u64,
            len,
        });
        QUEUED.store(true, Ordering::Release);
        Ok(())
    }
}

fn no_upload_memory() {
    static SAID: std::sync::Once = std::sync::Once::new();
    SAID.call_once(|| tracing::warn!("the fed graphics heap: no upload memory; a range did not go up (said once)"));
}

/// Registers `shadow` as the fed graphics heap and queues its initial full upload.
pub(crate) fn fill(shadow: &Arc<Shadow>) -> bool {
    let (start, len) = shadow.span();
    let (start, end) = (start as usize, (start + len) as usize);
    crate::watch::materialize(start, end - start);
    let mut made: Option<Made> = None;
    loop {
        let mut feed = feed();
        if feed.heap.is_some() {
            drop(feed);
            drop(made);
            return false;
        }
        if let Err(want) = feed.queue(start, start, end, &mut made) {
            drop(feed);
            drop(made.take());
            match want.make() {
                Some(m) => {
                    made = Some(m);
                    continue;
                }
                None => {
                    no_upload_memory();
                    return false;
                }
            }
        }
        feed.heap = Some(Heap {
            start,
            end,
            shadow: shadow.clone(),
        });
        let _ = FED.set(shadow.clone());
        RANGE[0].store(start as u64, Ordering::Release);
        RANGE[1].store(end as u64, Ordering::Release);
        drop(feed);
        drop(made);
        tracing::info!(
            "the title's graphics heap {start:#x}+{len:#x}: one buffer in the card's memory, fed from title memory at the title's announcements through the copy queue; nothing compared, nothing fetched back, no guards"
        );
        return true;
    }
}

/// Returns the fed heap shadow if `[start, start + len)` lies inside it.
pub(crate) fn holding(start: u64, len: u64) -> Option<Arc<Shadow>> {
    copy_holding(start, len).cloned()
}

/// Returns whether `[at, at + len)` lies inside the fed heap range.
pub(crate) fn holds(at: u64, len: u64) -> bool {
    let end = RANGE[1].load(Ordering::Acquire);
    end != 0 && at >= RANGE[0].load(Ordering::Acquire) && at.saturating_add(len) <= end
}

/// Lock-free lookup of the fed heap shadow when `[at, at + len)` lies inside it.
pub(crate) fn copy_holding(at: u64, len: u64) -> Option<&'static Arc<Shadow>> {
    if !holds(at, len) {
        return None;
    }
    FED.get()
}

/// Returns `(buffer, start_addr, byte_len)` for the fed heap card buffer once created.
#[allow(dead_code)]
pub(crate) fn card_buffer() -> Option<(ID3D12Resource, u64, u64)> {
    let shadow = FED.get()?;
    let (start, len) = shadow.span();
    Some((shadow.buffer.clone(), start, len))
}

/// Subtracts sorted, non-overlapping `skip` intervals from `[from, to)`.
fn outside(from: usize, to: usize, skip: &[(usize, usize)]) -> Vec<(usize, usize)> {
    let mut out = Vec::new();
    let mut at = from;
    for &(a, b) in skip.iter().filter(|&&(a, b)| a < to && b > from) {
        if a > at {
            out.push((at, a));
        }
        at = at.max(b);
    }
    if at < to {
        out.push((at, to));
    }
    out
}

/// Merges overlapping or adjacent `[from, to)` intervals into sorted disjoint form.
fn merge_ranges(ranges: &[(usize, usize)]) -> Vec<(usize, usize)> {
    let mut own: Vec<(usize, usize)> = ranges.iter().copied().filter(|&(a, b)| a < b).collect();
    own.sort_unstable();
    let mut joined: Vec<(usize, usize)> = Vec::with_capacity(own.len());
    for (a, b) in own {
        match joined.last_mut() {
            Some(last) if a <= last.1 => last.1 = last.1.max(b),
            _ => joined.push((a, b)),
        }
    }
    joined
}

/// Announces that `[address, address + len)` of title memory is final and should
/// be uploaded into the fed heap card buffer ahead of the next host submission.
pub fn written(address: usize, len: usize, event: Event) {
    if len == 0 || !on() {
        return;
    }
    let end = address.saturating_add(len);
    let (start, stop) = (
        RANGE[0].load(Ordering::Acquire) as usize,
        RANGE[1].load(Ordering::Acquire) as usize,
    );
    if stop != 0 && (address >= stop || end <= start) {
        return;
    }
    let mut at = address;
    let mut made: Option<Made> = None;
    let mut refused = false;
    loop {
        let mut feed = feed();
        let held = std::time::Instant::now();
        let Some(heap) = &feed.heap else {
            drop(feed);
            drop(made);
            count(DROPPED, 1);
            count(DROPPED + 1, len as u64);
            return;
        };
        let (start, from, to) = (heap.start, at.max(heap.start), end.min(heap.end));
        let mut wanted: Option<(Want, usize)> = None;
        if from < to {
            let pieces = outside(from, to, &feed.cards_own);
            let mut kept = 0;
            for (a, b) in pieces {
                match feed.queue(start, a, b, &mut made) {
                    Ok(()) => {
                        kept += b - a;
                        count(2 * event as usize, 1);
                        count(2 * event as usize + 1, (b - a) as u64);
                    }
                    Err(want) => {
                        wanted = Some((want, a));
                        break;
                    }
                }
            }
            let passed = wanted.as_ref().map_or(to, |w| w.1) - from;
            if kept < passed {
                if !refused {
                    count(REFUSED, 1);
                    refused = true;
                }
                count(REFUSED + 1, (passed - kept) as u64);
            }
        }
        drop(feed);
        count(HELD_US, held.elapsed().as_micros() as u64);
        drop(made.take());
        let Some((want, a)) = wanted else { return };
        match want.make() {
            Some(m) => made = Some(m),
            None => {
                no_upload_memory();
                return;
            }
        }
        at = a;
    }
}

/// Announces that the layer itself wrote `[at, at + len)` in title memory.
pub(crate) fn layer_wrote(at: usize, len: usize) {
    let (start, end) = (
        RANGE[0].load(Ordering::Acquire) as usize,
        RANGE[1].load(Ordering::Acquire) as usize,
    );
    if end != 0 && at < end && at.saturating_add(len) > start {
        written(at, len, Event::Layer);
    }
}

/// Updates the card-only destination exclusions (frame heaps 4 and 5).
pub fn cards_own(ranges: &[(usize, usize)]) {
    feed().cards_own = merge_ranges(ranges);
}

/// Records the named sub-regions of the heap (no-op in non-check builds).
pub fn regions(named: &[Region]) {
    let _ = named;
}

/// Records the transient pool bounds `[range.0, range.1)`.
pub fn transient_pool(range: (usize, usize)) {
    TRANSIENT[0].store(range.0 as u64, Ordering::Relaxed);
    TRANSIENT[1].store(range.1 as u64, Ordering::Relaxed);
}

/// Marks a frame-heap flip completion.
pub fn flipped() {}

/// Whether uploads wait to be flushed ahead of the next host submission.
pub(crate) fn queued() -> bool {
    QUEUED.load(Ordering::Acquire)
}

/// Flushes queued heap uploads to the dedicated copy queue before submission `number`.
pub(crate) fn send(host: &crate::host::Host, number: u64) {
    let (queued, buffer) = {
        let mut feed = feed();
        QUEUED.store(false, Ordering::Release);
        let queued = std::mem::take(&mut feed.queued);
        for q in &queued {
            feed.staging.taken(q.arena, number);
        }
        let Some(heap) = &feed.heap else { return };
        (queued, heap.shadow.buffer.clone())
    };
    if queued.is_empty() {
        return;
    }
    let copies: Vec<CopyUp> = queued
        .iter()
        .map(|q| CopyUp {
            class: CopyClass::Heap,
            to: buffer.clone(),
            from: q.buffer.clone(),
            offset: q.offset,
            at: q.at,
            len: q.len,
        })
        .collect();
    host.copy_send(number, &copies);
    for q in queued {
        if q.arena.is_none() {
            crate::host::retire(q.buffer);
        }
    }
}

/// Releases spare staging arenas that have been idle past the timeout (`#1256`).
pub(crate) fn trim_uploads(finished: u64, now: u64) {
    let released = match FEED.try_lock() {
        Ok(mut feed) => feed.staging.trim(finished, now),
        Err(_) => return,
    };
    if !released.is_empty() {
        tracing::debug!(arenas = released.len(), "fed graphics heap: released idle upload arenas");
    }
}

/// Emits per-frame heap-feed upload statistics when the card buffer is active.
pub(crate) fn line(frames: f64) {
    let c: [u64; 2 * EVENTS + 6] = std::array::from_fn(|i| COUNTS[i].swap(0, Ordering::Relaxed));
    if !made() {
        return;
    }
    let n = |v: u64| v as f64 / frames;
    let mb = |v: u64| v as f64 / 1e6 / frames;
    let e = |event: Event| (n(c[2 * event as usize]), mb(c[2 * event as usize + 1]));
    let [w, f, r, k, t, m, p, i, l] = [
        Event::WriteBack,
        Event::Flip,
        Event::TransientRelease,
        Event::TransientKick,
        Event::TransientRetired,
        Event::Material,
        Event::RecordPool,
        Event::InstanceLists,
        Event::Layer,
    ]
    .map(e);
    tracing::debug!(
        "fed graphics heap/frame: writeback {:.1} ({:.2} MB), flip {:.1} ({:.2} MB), rel {:.1} ({:.2} MB), kick {:.1} ({:.2} MB), ret {:.1} ({:.2} MB), mat {:.1} ({:.2} MB), rec {:.1} ({:.2} MB), inst {:.1} ({:.2} MB), layer {:.1} ({:.2} MB); refused {:.2} ({:.3} MB), dropped {:.2} ({:.3} MB); lock {:.0} us; faulted {:.2}",
        w.0,
        w.1,
        f.0,
        f.1,
        r.0,
        r.1,
        k.0,
        k.1,
        t.0,
        t.1,
        m.0,
        m.1,
        p.0,
        p.1,
        i.0,
        i.1,
        l.0,
        l.1,
        n(c[REFUSED]),
        mb(c[REFUSED + 1]),
        n(c[DROPPED]),
        mb(c[DROPPED + 1]),
        n(c[HELD_US]),
        n(c[FAULTED]),
    );
}

#[cfg(test)]
mod tests {
    use super::{merge_ranges, outside};

    #[test]
    fn outside_subtracts_sorted_skip_intervals() {
        let skip = vec![(150, 200), (300, 350)];
        assert_eq!(outside(100, 400, &skip), vec![(100, 150), (200, 300), (350, 400)]);
        assert_eq!(outside(150, 200, &skip), Vec::<(usize, usize)>::new());
        assert_eq!(outside(175, 325, &skip), vec![(200, 300)]);
        assert_eq!(outside(0, 50, &skip), vec![(0, 50)]);
    }

    #[test]
    fn merge_ranges_sorts_and_joins_touching_spans() {
        let joined = merge_ranges(&[(300, 350), (100, 200), (200, 250), (240, 310), (50, 50)]);
        assert_eq!(joined, vec![(100, 350)]);
    }
}
