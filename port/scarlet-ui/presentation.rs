// SPDX-License-Identifier: MIT
// Map renderer failures to the Player bridge status without owning frame pacing.
use scarlet_ui_core::error::{Error, RenderFailureKind};

pub(crate) fn present_error(failed: &mut bool, frame: u64, error: Error) -> i32 {
    if matches!(&error, Error::RenderFailure(failure)
        if matches!(failure.kind, RenderFailureKind::Busy | RenderFailureKind::Rejected)) {
        // The backend certifies retirement and preserves the previous display.
        // Player owns pacing: encode its next framebuffer on the next tick;
        // never replay this frame or retry an unclassified render error here.
        eprintln!("SCARLET_UI_FRAME_NOT_PRESENTED frame={frame} {error}");
        return 0;
    }
    eprintln!("SCARLET_UI_PRESENT_FAILED frame={frame} {error:?}");
    *failed = true;
    -1
}

#[cfg(test)]
mod tests {
    use super::*;
    use scarlet_ui_core::error::RenderFailure;

    fn failure(kind: RenderFailureKind) -> Error {
        Error::RenderFailure(RenderFailure {kind, reason: "test frame failure".into()})
    }

    #[test]
    fn recoverable_frames_do_not_request_player_exit() {
        let mut failed = false;
        for (frame, kind) in [RenderFailureKind::Busy, RenderFailureKind::Rejected,
            RenderFailureKind::Busy].into_iter().enumerate() {
            assert_eq!(present_error(&mut failed, frame as u64, failure(kind)), 0);
            assert!(!failed, "poll must not synthesize a fatal close after a recoverable frame failure");
        }
        assert_eq!(present_error(&mut failed, 3, failure(RenderFailureKind::RecoveryRequired)), -1);
        assert!(failed, "a later device failure must still close the Player");
    }

    #[test]
    fn unclassified_and_other_failures_still_request_player_exit() {
        for error in [Error::RenderError, failure(RenderFailureKind::RecoveryRequired),
            Error::ConnectionFailed] {
            let mut failed = false;
            assert_eq!(present_error(&mut failed, 5, error), -1);
            assert!(failed);
        }
    }
}
