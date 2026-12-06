//! Title virtual-memory reservations tagged with console XMem flags.
//!
//! Tracks reservation ranges and their XMem allocation flags so the GPU
//! subsystem can recognize graphics-heap sub-ranges (`GRAPHICS_HEAP = 0x27`)
//! when feeding title heaps directly into card buffers.
//!
//! Ported from larp (`crates/larp-gpu/src/regions.rs`, GPL-3.0-or-later).

use std::sync::RwLock;

/// XMem flags of the title reservations that make up its graphics heap.
pub const GRAPHICS_HEAP: u64 = 0x27;

#[derive(Clone, Copy)]
struct Region {
    base: usize,
    len: usize,
    flags: u64,
}

static REGIONS: RwLock<Vec<Region>> = RwLock::new(Vec::new());

/// Records a title virtual-memory reservation `[base, base + len)` with `flags`.
/// Re-reserving the exact same range updates its flags in place.
pub fn title_region_reserved(base: usize, len: usize, flags: u64) {
    if len == 0 {
        return;
    }
    let mut regions = REGIONS.write().unwrap_or_else(|e| e.into_inner());
    if let Some(existing) = regions.iter_mut().find(|r| r.base == base && r.len == len) {
        existing.flags = flags;
        return;
    }
    regions.push(Region { base, len, flags });
}

/// Removes tracked reservations rooted at `base` when released.
pub fn title_region_freed(base: usize) {
    let mut regions = REGIONS.write().unwrap_or_else(|e| e.into_inner());
    regions.retain(|r| r.base != base);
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

    // Tests mutate the process-global `REGIONS` table with distinct address ranges,
    // and serialize updates/checks to avoid cross-test interference.
    static TEST_LOCK: Mutex<()> = Mutex::new(());

    #[test]
    fn tracks_contiguous_graphics_heap_and_release() {
        let _guard = TEST_LOCK.lock().unwrap_or_else(|e| e.into_inner());
        let b1 = 0x10_0000_0000usize;
        let b2 = 0x10_0010_0000usize;
        let b_other = 0x10_0020_0000usize;

        title_region_reserved(b1, 0x10_0000, GRAPHICS_HEAP);
        title_region_reserved(b2, 0x10_0000, GRAPHICS_HEAP);
        title_region_reserved(b_other, 0x10_0000, 0x11);

        // Inside single reservation and across contiguous boundary.
        assert!(in_graphics_heap(b1, b1 + 0x1000));
        assert!(in_graphics_heap(b1 + 0x8000, b2 + 0x10_0000));
        assert!(in_graphics_heap(b1, b2 + 0x10_0000));

        // Partial spillover outside or into non-graphics reservation fails.
        assert!(!in_graphics_heap(b1 - 0x1000, b1 + 0x1000));
        assert!(!in_graphics_heap(b2, b_other + 0x1000));
        assert!(!in_graphics_heap(b_other, b_other + 0x1000));

        // Empty or inverted ranges return false.
        assert!(!in_graphics_heap(b1, b1));
        assert!(!in_graphics_heap(b1 + 0x1000, b1));

        // Re-reserving the same base+len updates its flags.
        title_region_reserved(b2, 0x10_0000, 0x01);
        assert!(!in_graphics_heap(b1, b2 + 0x1000));
        title_region_reserved(b2, 0x10_0000, GRAPHICS_HEAP);
        assert!(in_graphics_heap(b1, b2 + 0x10_0000));

        // Releasing removes coverage.
        title_region_freed(b1);
        assert!(!in_graphics_heap(b1, b1 + 0x1000));
        assert!(in_graphics_heap(b2, b2 + 0x1000));
        title_region_freed(b2);
        title_region_freed(b_other);
    }
}
