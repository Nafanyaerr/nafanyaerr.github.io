import AppKit
import CoreGraphics

guard let sim = NSRunningApplication.runningApplications(withBundleIdentifier: "com.apple.iphonesimulator").first else {
    fputs("Simulator.app is not running\n", stderr)
    exit(2)
}
sim.activate(options: [.activateAllWindows])
let vk: UInt16 = CommandLine.arguments[1] == "left" ? 123 : 124
guard let down = CGEvent(keyboardEventSource: nil, virtualKey: vk, keyDown: true),
      let up = CGEvent(keyboardEventSource: nil, virtualKey: vk, keyDown: false) else { exit(3) }
down.flags = .maskCommand
up.flags = .maskCommand
down.postToPid(sim.processIdentifier)
usleep(30000)
up.postToPid(sim.processIdentifier)
