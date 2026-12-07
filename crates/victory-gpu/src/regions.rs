//! Title virtual-memory reservations tagged with console XMem flags.
//!
//! Tracks reservation ranges, graphics-heap sub-ranges (`GRAPHICS_HEAP = 0x27`),
//! and GPU-owned alias pool ranges (`POOL`) so GPU-side shadow copies avoid
//! redundant CPU refreshes and copy-backs.
//!
//! Ported from larp (`crates/larp-gpu/src/regions.rs`, GPL-3.0-or-later).

use std::collections::BTreeMap;
use std::sync::atomic::{AtomicBool, Ordering::Relaxed};
use std::sync::{OnceLock, RwLock};

/// XMem flags of the title reservations that make up its graphics heap.
pub const GRAPHICS_HEAP: u64 = 0x27;

/// XMem `(kind, flags, protect)` of the title's alias pool reservation
/// (`MEM_RESERVE | 64 KiB pages, 0x23, 0x2404`).
const POOL: (u32, u64, u32) = (0x2040_2000, 0x23, 0x2404);

#[derive(Clone, Copy)]
struct Region {
    base: usize,
    len: usize,
    flags: u64,
}

static REGIONS: RwLock<Vec<Region>> = RwLock::new(Vec::new());
/// GPU-owned `[base, end)` spans keyed by `base`.
static OWNED: RwLock<BTreeMap<usize, usize>> = RwLock::new(BTreeMap::new());
static ANY_OWNED: AtomicBool = AtomicBool::new(false);

fn alias_owned_enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("VICTORY_ALIAS_OWNED").is_none_or(|v| v != "0"))
}

fn trim_owned(owned: &mut BTreeMap<usize, usize>, base: usize, end: usize) {
    let overlapping: Vec<(usize, usize)> = owned
        .iter()
        .filter(|&(&b, &e)| b < end && e > base)
        .map(|(&b, &e)| (b, e))
        .collect();
    for (b, e) in overlapping {
        tracing::debug!(
            base = format_args!("{b:#x}"),
            len = format_args!("{:#x}", e - b),
            by = format_args!("{base:#x}+{:#x}", end - base),
            "alias pool: a reservation of it was given back: another reservation lies over it"
        );
        owned.remove(&b);
        if b < base {
            owned.insert(b, base);
        }
        if end < e {
            owned.insert(end, e);
        }
    }
}

fn update_owned(base: usize, len: usize, kind: u32, flags: u64, protect: u32, title_placed: bool) {
    if !alias_owned_enabled() || len == 0 {
        return;
    }
    if title_placed && (kind, flags, protect) != POOL {
        return;
    }
    let Some(end) = base.checked_add(len) else {
        return;
    };
    let mut owned = OWNED.write().unwrap_or_else(|e| e.into_inner());
    if (kind, flags, protect) == POOL {
        let held = owned.range(..=base).next_back().is_some_and(|(_, &e)| end <= e);
        if !held {
            owned.clear();
            owned.insert(base, end);
            tracing::info!(
                "alias pool {base:#x}+{len:#x}: memory the GPU owns (VICTORY_ALIAS_OWNED); \
                 host copies live on the card alone, nothing refreshed or copied back"
            );
        }
    } else {
        trim_owned(&mut owned, base, end);
    }
    ANY_OWNED.store(!owned.is_empty(), Relaxed);
}

/// Records a title virtual-memory reservation `[base, base + len)` with XMem attributes.
/// Re-reserving the exact same range updates its flags in place.
pub fn title_region_reserved(
    base: usize,
    len: usize,
    kind: u32,
    flags: u64,
    protect: u32,
    title_placed: bool,
) {
    if len == 0 {
        return;
    }
    update_owned(base, len, kind, flags, protect, title_placed);
    let mut regions = REGIONS.write().unwrap_or_else(|e| e.into_inner());
    if let Some(existing) = regions.iter_mut().find(|r| r.base == base && r.len == len) {
        existing.flags = flags;
        return;
    }
    regions.push(Region { base, len, flags });
}

/// Removes tracked reservations rooted at `base` when released.
pub fn title_region_freed(base: usize) {
    {
        let mut owned = OWNED.write().unwrap_or_else(|e| e.into_inner());
        if owned.remove(&base).is_some() {
            ANY_OWNED.store(!owned.is_empty(), Relaxed);
        }
    }
    let mut regions = REGIONS.write().unwrap_or_else(|e| e.into_inner());
    regions.retain(|r| r.base != base);
}

/// Returns whether all of `[at, at + len)` is GPU-owned memory; a `len` of 0 checks `at`.
pub(crate) fn owned(at: usize, len: usize) -> bool {
    if !ANY_OWNED.load(Relaxed) {
        return false;
    }
    let end = at.saturating_add(len.max(1));
    let owned = OWNED.read().unwrap_or_else(|e| e.into_inner());
    owned.range(..=at).next_back().is_some_and(|(_, &e)| end <= e)
}

/// Returns whether any byte of `[at, at + len)` lies in GPU-owned memory.
#[allow(dead_code)]
pub(crate) fn touches_owned(at: usize, len: usize) -> bool {
    if len == 0 || !ANY_OWNED.load(Relaxed) {
        return false;
    }
    let end = at.saturating_add(len);
    let owned = OWNED.read().unwrap_or_else(|e| e.into_inner());
    owned.range(..end).next_back().is_some_and(|(_, &e)| e > at)
}

fn with_flags(flags: u64) -> Vec<(usize, usize)> {
    let regions = REGIONS.read().unwrap_or_else(|e| e.into_inner());
    regions
        .iter()
        .filter(|r| r.flags == flags)
        .map(|r| (r.base, r.len))
        .collect()
}

/// Returns whether `[at, end)` is non-empty and covered by contiguous/overlapping
/// graphics-heap reservations (`GRAPHICS_HEAP`).
pub fn in_graphics_heap(at: usize, end: usize) -> bool {
    if at >= end {
        return false;
    }
    let mut regions = with_flags(GRAPHICS_HEAP);
    regions.sort_unstable();
    let mut reached = at;
    for (base, len) in regions {
        if base <= reached {
            reached = reached.max(base.saturating_add(len));
        }
    }
    reached >= end
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Mutex;

    // Tests mutate process-global tables; serialize to avoid cross-test interference.
    static TEST_LOCK: Mutex<()> = Mutex::new(());

    #[test]
    fn tracks_contiguous_graphics_heap_and_release() {
        let _guard = TEST_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let b1 = 0x10_0000_0000usize;
        let b2 = 0x10_0010_0000usize;
        let b_other = 0x10_0020_0000usize;

        title_region_reserved(b1, 0x10_0000, 0x42000, GRAPHICS_HEAP, 0x2404, false);
        title_region_reserved(b2, 0x10_0000, 0x42000, GRAPHICS_HEAP, 0x2404, true);
        title_region_reserved(b_other, 0x10_0000, 0x42000, 0x11, 0x4, false);

        assert!(in_graphics_heap(b1, b1 + 0x1000));
        assert!(in_graphics_heap(b1 + 0x8000, b2 + 0x10_0000));
        assert!(in_graphics_heap(b1, b2 + 0x10_0000));

        assert!(!in_graphics_heap(b1 - 0x1000, b1 + 0x1000));
        assert!(!in_graphics_heap(b2, b_other + 0x1000));
        assert!(!in_graphics_heap(b_other, b_other + 0x1000));
        assert!(!in_graphics_heap(b1, b1));
        assert!(!in_graphics_heap(b1 + 0x1000, b1));

        title_region_reserved(b2, 0x10_0000, 0x42000, 0x01, 0x4, false);
        assert!(!in_graphics_heap(b1, b2 + 0x1000));
        title_region_reserved(b2, 0x10_0000, 0x42000, GRAPHICS_HEAP, 0x2404, false);
        assert!(in_graphics_heap(b1, b2 + 0x10_0000));

        title_region_freed(b1);
        assert!(!in_graphics_heap(b1, b1 + 0x1000));
        assert!(in_graphics_heap(b2, b2 + 0x1000));
        title_region_freed(b2);
        title_region_freed(b_other);
    }

    #[test]
    fn tracks_alias_pool_owned_splits_replacement_and_free() {
        let _guard = TEST_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let pool1 = 0x20_0000_0000usize;
        let len1 = 0x100_0000usize;
        let pool2 = 0x21_0000_0000usize;

        title_region_reserved(pool1, len1, POOL.0, POOL.1, POOL.2, false);
        assert!(owned(pool1, 0x1000));
        assert!(owned(pool1 + len1 - 0x1000, 0x1000));
        assert!(!owned(pool1 - 0x1000, 0x2000));
        assert!(touches_owned(pool1 - 0x1000, 0x2000));

        // Title-placed sub-call does not split the owned pool.
        title_region_reserved(pool1 + 0x20_0000, 0x10_0000, 0x20_3000, 0x23, 0x4, true);
        assert!(owned(pool1 + 0x20_0000, 0x10_0000));

        // Non-placed different reservation splits the owned pool around itself.
        title_region_reserved(pool1 + 0x20_0000, 0x10_0000, 0x20_3000, 0x23, 0x4, false);
        assert!(owned(pool1, 0x20_0000));
        assert!(!owned(pool1 + 0x20_0000, 0x10_0000));
        assert!(!owned(pool1 + 0x1f_0000, 0x2_0000));
        assert!(owned(pool1 + 0x30_0000, len1 - 0x30_0000));

        // Reserving the next pool replaces prior pool spans.
        title_region_reserved(pool2, 0x40_0000, POOL.0, POOL.1, POOL.2, false);
        assert!(!owned(pool1, 0x1000));
        assert!(owned(pool2, 0x40_0000));

        title_region_freed(pool2);
        assert!(!owned(pool2, 0x1000));
    }
}
