//! A cheaper front pass (`VICTORY_FRONT_FAST=1`, off by default), after
//! RedLightDOWN/VIvidia's `host/fast.rs` (GPL-3.0, from the Whiplash build):
//! - **longest first**: copy spans of [`LONG`] bytes or more are claimed one
//!   per claim, longest first, after the textures (already one per claim), so
//!   no long copy is left for the end of the join;
//! - **the rest in blocks**: short spans are claimed up to [`BLOCK`] at a time
//!   (about eight claims per helper thread), and the time and bytes of a claim
//!   go to the shared `PREPARING` counters once per claim, not once per span.
//!
//! VIvidia measured it together with two changes this tree already has
//! (retired objects dropped aside, unchanged R8 planes left out): 49.5 to
//! 37.3 ms a frame on an RTX 4090 at 720p. Its share alone is not known.

/// A copy span of this many bytes or more counts as long.
pub(super) const LONG: usize = 1 << 20;

/// The most short spans to a claim.
pub(super) const BLOCK: usize = 64;

/// Whether the fast front pass is on (`VICTORY_FRONT_FAST=1`).
pub(super) fn on() -> bool {
    crate::asked_for!("VICTORY_FRONT_FAST")
}

/// `dirty` (`(span index, from, to)`) put in claim order: the long spans
/// first, longest first (ties in their order), then the rest in their order.
/// Returns how many are long.
pub(super) fn order(dirty: &mut [(usize, usize, usize)]) -> usize {
    // A stable sort on (short, longest first): long spans keep their order on
    // equal length, short ones keep theirs.
    dirty.sort_by_key(|&(_, from, to)| {
        let len = to.saturating_sub(from);
        if len >= LONG {
            (false, std::cmp::Reverse(len))
        } else {
            (true, std::cmp::Reverse(0))
        }
    });
    dirty.iter().take_while(|&&(_, from, to)| to.saturating_sub(from) >= LONG).count()
}

/// Short spans to a claim: about eight claims per thread, 1 to [`BLOCK`].
pub(super) fn block_for(rest: usize, threads: usize) -> usize {
    (rest / (threads.max(1) * 8)).clamp(1, BLOCK)
}

/// How many claims `n` spans make with `long` of them alone and the rest
/// `block` at a time.
pub(super) fn claims(n: usize, long: usize, block: usize) -> usize {
    long + (n - long).div_ceil(block.max(1))
}

/// The spans of claim `c`: `[from, to)` in the ordered list.
pub(super) fn claim(n: usize, long: usize, block: usize, c: usize) -> (usize, usize) {
    if c < long {
        return (c, c + 1);
    }
    let from = long + (c - long) * block.max(1);
    (from, (from + block.max(1)).min(n))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn long_spans_first_longest_first_rest_in_order() {
        let mb = LONG;
        let mut dirty = vec![(0, 0, 10), (1, 0, mb), (2, 0, 20), (3, 0, 3 * mb), (4, 0, mb), (5, 0, 30)];
        let long = order(&mut dirty);
        assert_eq!(long, 3);
        let ids: Vec<usize> = dirty.iter().map(|d| d.0).collect();
        assert_eq!(ids, [3, 1, 4, 0, 2, 5]);
    }

    #[test]
    fn claims_cover_every_span_once() {
        for (n, long, block) in [(0, 0, 1), (5, 0, 2), (7, 3, 2), (100, 4, 64), (3, 3, 8)] {
            let mut seen = vec![0u8; n];
            for c in 0..claims(n, long, block) {
                let (from, to) = claim(n, long, block, c);
                assert!(from < to && to <= n);
                if c < long {
                    assert_eq!(to - from, 1);
                }
                for s in &mut seen[from..to] {
                    *s += 1;
                }
            }
            assert!(seen.iter().all(|&s| s == 1), "{n} {long} {block}");
        }
    }

    #[test]
    fn blocks_about_eight_claims_a_thread() {
        assert_eq!(block_for(0, 4), 1);
        assert_eq!(block_for(31, 4), 1);
        assert_eq!(block_for(320, 4), 10);
        assert_eq!(block_for(100_000, 4), BLOCK);
    }
}
