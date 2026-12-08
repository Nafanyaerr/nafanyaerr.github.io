import XCTest

final class SafariTests: XCTestCase {
    func testOrientationBridge() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("safari-orientation-bridge")
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let request = dir.appendingPathComponent("request")
        let ack = dir.appendingPathComponent("ack")
        XCUIDevice.shared.orientation = .portrait
        safari.open(try XCTUnwrap(URL(string: "https://afonina.uk/about.html#about-making")))
        try Data().write(to: dir.appendingPathComponent("ready"))
        let deadline = Date().addingTimeInterval(720)
        while Date() < deadline {
            if let command = try? String(contentsOf: request, encoding: .utf8) {
                try FileManager.default.removeItem(at: request)
                if command == "stop" { return }
                let parts = command.split(separator: " ")
                if parts.first == "tap", parts.count == 3, let x = Double(parts[1]), let y = Double(parts[2]) {
                    safari.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: x, dy: y)).tap()
                } else {
                    XCUIDevice.shared.orientation = command == "left" ? .landscapeLeft : .portrait
                }
                try command.write(to: ack, atomically: true, encoding: .utf8)
            }
            Thread.sleep(forTimeInterval: 0.01)
        }
    }
    private let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
    private let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")

    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    override func tearDownWithError() throws {
        if testRun?.hasSucceeded == false {
            capture("Failure")
            let tree = XCTAttachment(string: safari.debugDescription + "\n--- SpringBoard ---\n" + springboard.debugDescription)
            tree.name = "Safari and SpringBoard accessibility trees"
            tree.lifetime = .keepAlways
            add(tree)
        }
    }

    private func capture(_ name: String) {
        let shot = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        shot.name = name
        shot.lifetime = .keepAlways
        add(shot)
    }

    // iOS 18 and later may cover the first URL with Safari's welcome,
    // browser-choice or privacy prompt. Only interact with named setup controls.
    @discardableResult private func dismissSetup() -> Bool {
        let titles = ["Continue", "Get Started", "Use Safari", "Set as Default", "Set as Default Browser",
                      "Not Now", "Maybe Later", "Done", "Continue to Safari", "Allow", "OK"]
        for app in [safari, springboard] {
            let buttons = app.buttons.matching(NSPredicate(format: "label IN %@", titles))
            for button in buttons.allElementsBoundByIndex where button.isHittable && button.isEnabled {
                button.tap()
                return true
            }
            let chooser = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] %@", "default browser")).firstMatch
            if chooser.exists {
                let choice = app.descendants(matching: .any).matching(NSPredicate(format: "label == %@", "Safari")).firstMatch
                if choice.exists && choice.isHittable {
                    choice.tap()
                    return true
                }
            }
        }
        return false
    }

    func testOrnamentsOnPublishedPages() throws {
        let home = try XCTUnwrap(URL(string: "https://afonina.uk/#selected-work"))
        let about = try XCTUnwrap(URL(string: "https://afonina.uk/about.html#about-making"))
        let web = safari.webViews.firstMatch
        let project = web.links.matching(NSPredicate(format: "label CONTAINS[c] %@", "Business Phone Platform")).firstMatch
        XCUIDevice.shared.orientation = .portrait
        XCUIDevice.shared.press(.home)
        safari.activate()
        _ = dismissSetup()
        safari.open(home)
        var reopen = false
        let deadline = Date().addingTimeInterval(65)
        while !project.exists && Date() < deadline {
            if dismissSetup() { reopen = true }
            else if reopen { reopen = false; safari.open(home) }
            else { RunLoop.current.run(until: Date().addingTimeInterval(0.4)) }
        }
        XCTAssertTrue(project.exists, "Selected work must load in MobileSafari")
        if !project.isHittable { web.swipeUp() }
        capture("01 Selected work")
        project.tap()
        let title = web.descendants(matching: .any).matching(NSPredicate(format: "label == %@", "CallGrid")).firstMatch
        XCTAssertTrue(title.waitForExistence(timeout: 30), "First tap should open the project")
        safari.open(about)
        let portrait = web.links.matching(NSPredicate(format: "label CONTAINS[c] %@", "holding balls of yarn")).firstMatch
        XCTAssertTrue(portrait.waitForExistence(timeout: 30), "About portrait is present")
        capture("02 Portrait About")
        portrait.tap()
        let close = web.buttons.matching(NSPredicate(format: "label CONTAINS[c] %@", "Close full-screen image")).firstMatch
        XCTAssertTrue(close.waitForExistence(timeout: 20), "One tap should open the photo")
        close.tap()
        XCUIDevice.shared.orientation = .landscapeLeft
        defer { XCUIDevice.shared.orientation = .portrait }
        XCTAssertTrue(portrait.waitForExistence(timeout: 15), "About survives rotation")
        capture("03 Landscape About")
        portrait.tap()
        XCTAssertTrue(close.waitForExistence(timeout: 20), "Photo opens after rotation")
        close.tap()
    }
}
