//! Cold-chunk skip for the write-watch sweep (`VICTORY_COLD_SKIP=1`; off by default).
//!
//! The idea comes from the larp lineage's `cold_skip.rs` (GPL-3.0, as this
//! project): a refresh of a large host copy walked every 64 KiB page of its
//! range to find that nearly nothing was written. Here a copy remembers, for
//! each 2 MiB chunk (`CHUNK_PAGES` pages counted from the start of the copy),
//! the asking after which a walk of the whole chunk left every page taken
//! and fresh. A later refresh passes over the chunk in one step when none of
//! the writes it was told of there is newer than that asking.
//!
//! The larp version keeps a write mark per chunk in its journal shards. Here
//! the refresh is handed the written pages already, and a page's `copied`
//! note never goes down, so the notes alone say it exactly: a chunk whose
//! pages were all taken at or after the asking `v`, with no write after `v`,
//! has every page fresh, which is what the page by page walk would find.

/// Pages of a chunk: 2 MiB of 64 KiB pages.
pub(crate) const CHUNK_PAGES: usize = 32;

/// `VICTORY_COLD_SKIP=1` (off by default).
pub(crate) fn on() -> bool {
    crate::asked_for!("VICTORY_COLD_SKIP")
}

/// Chunks of a copy of `pages` pages.
pub(crate) fn chunks(pages: usize) -> usize {
    pages.div_ceil(CHUNK_PAGES)
}

/// Where `written` (page, asking; in page order) goes on past page `end`, if
/// no write of pages from `at` on, before `end`, is newer than `verified`
/// (nonzero): the index of its first entry at or after `end`. `None`: a
/// newer write lies in the chunk, which must be walked.
pub(crate) fn quiet(written: &[(usize, u64)], mut at: usize, end: usize, verified: u64) -> Option<usize> {
    if verified == 0 {
        return None;
    }
    while let Some(&(page, write)) = written.get(at) {
        if page >= end {
            break;
        }
        if write > verified {
            return None;
        }
        at += 1;
    }
    Some(at)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_chunk_never_verified_is_walked() {
        assert_eq!(quiet(&[], 0, 32, 0), None);
    }

    #[test]
    fn writes_not_after_the_verifying_asking_are_passed_over() {
        let written = [(1, 5), (3, 7), (40, 9)];
        assert_eq!(quiet(&written, 0, 32, 7), Some(2));
        assert_eq!(quiet(&written, 0, 32, 6), None);
        assert_eq!(quiet(&written, 2, 64, 9), Some(3));
    }

    #[test]
    fn chunks_round_up() {
        assert_eq!((chunks(0), chunks(1), chunks(32), chunks(33)), (0, 1, 1, 2));
    }
}
