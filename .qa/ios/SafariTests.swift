import XCTest

final class SafariTests: XCTestCase {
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

    func testContactHistoryAndProject() throws {
        let url = try XCTUnwrap(URL(string: "https://afonina.uk/contact.html"))
        let web = safari.webViews.firstMatch
        let contact = web.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS[c] %@", "Or just say hi")).firstMatch

        XCUIDevice.shared.press(.home)
        safari.activate()
        _ = dismissSetup()
        // Apple's native URL launch API targets MobileSafari explicitly. It
        // also works if the simctl openurl request was consumed by onboarding.
        safari.open(url)
        var reopen = false
        let deadline = Date().addingTimeInterval(65)
        while !contact.exists && Date() < deadline {
            if dismissSetup() {
                reopen = true
            } else if reopen {
                reopen = false
                safari.open(url)
            } else {
                RunLoop.current.run(until: Date().addingTimeInterval(0.4))
            }
        }
        XCTAssertTrue(contact.exists, "Contact headline did not appear in MobileSafari.")
        for name in ["Email a@afonina.uk", "LinkedIn", "Telegram"] {
            XCTAssertTrue(web.links[name].firstMatch.exists, "Contact link missing: " + name)
        }
        capture("01 Contact")

        let history = web.links["History"].firstMatch
        XCTAssertTrue(history.isHittable, "History should be reachable from the header.")
        history.tap()
        let project = web.links.matching(NSPredicate(format: "label CONTAINS[c] %@", "Business Phone Platform")).firstMatch
        XCTAssertTrue(project.waitForExistence(timeout: 30), "A single tap should open History.")
        capture("02 History")
        if !project.isHittable { web.swipeUp() }
        project.tap()
        let title = web.descendants(matching: .any).matching(NSPredicate(format: "label == %@", "CallGrid")).firstMatch
        XCTAssertTrue(title.waitForExistence(timeout: 30), "A single tap should open the CallGrid case.")
        capture("03 CallGrid")
    }
}
