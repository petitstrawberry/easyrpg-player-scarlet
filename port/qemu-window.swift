// SPDX-License-Identifier: MIT
// Return only the isolated QEMU process's window, never other desktop content.
import CoreGraphics
import Foundation
import AppKit
let pid = Int(CommandLine.arguments[1])!
if CommandLine.arguments.contains("--hide") { NSRunningApplication(processIdentifier: pid_t(pid))?.hide() }
let items = CGWindowListCopyWindowInfo(.optionAll, kCGNullWindowID) as? [[String: Any]] ?? []
let windows = items.filter {
    let bounds = $0[kCGWindowBounds as String] as? [String: Any] ?? [:]
    return ($0[kCGWindowOwnerPID as String] as? Int) == pid &&
    ($0[kCGWindowLayer as String] as? Int) == 0 &&
    (bounds["Width"] as? Double ?? 0) >= 320 &&
    (bounds["Height"] as? Double ?? 0) >= 200
}
if windows.isEmpty {
    let own = items.filter { ($0[kCGWindowOwnerPID as String] as? Int) == pid }
    let candidates = items.filter { ($0[kCGWindowOwnerName as String] as? String)?.hasPrefix("qemu-system") ?? false }
    let diagnostic: [String: Any] = ["requested_pid": pid, "total_window_count": items.count, "qemu_windows": candidates,
        "own_windows": own, "screen_capture_allowed": CGPreflightScreenCaptureAccess(),
        "main_display_active": CGDisplayIsActive(CGMainDisplayID())]
    FileHandle.standardError.write(try JSONSerialization.data(withJSONObject: diagnostic, options: [.sortedKeys]))
}
let data = try JSONSerialization.data(withJSONObject: windows, options: [.sortedKeys])
FileHandle.standardOutput.write(data)
