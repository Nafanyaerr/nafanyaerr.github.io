import AppKit
import CoreGraphics
import Foundation

func fail(_ message: String) -> Never { fputs(message + "\n", stderr); exit(2) }
func now() -> Double { ProcessInfo.processInfo.systemUptime }
guard let sim = NSRunningApplication.runningApplications(withBundleIdentifier: "com.apple.iphonesimulator").first else {
    fail("No Simulator.app in this macOS login session")
}
func window() -> CGRect? {
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements], kCGNullWindowID) as? [[String:Any]] ?? []
    return list.filter { ($0[kCGWindowOwnerPID as String] as? NSNumber)?.int32Value == sim.processIdentifier && ($0[kCGWindowLayer as String] as? Int)==0 }
        .compactMap { ($0[kCGWindowBounds as String] as? [String:Any]).flatMap { CGRect(dictionaryRepresentation:$0 as CFDictionary) } }
        .filter { $0.width > 150 && $0.height > 150 }.max { $0.width*$0.height < $1.width*$1.height }
}
func json(_ obj:[String:Any]) { print(String(decoding:try! JSONSerialization.data(withJSONObject:obj),as:UTF8.self)); fflush(stdout) }
func rotate(_ left:Bool) {
    let key: UInt16 = left ? 123 : 124
    let d=CGEvent(keyboardEventSource:nil,virtualKey:key,keyDown:true)!
    let u=CGEvent(keyboardEventSource:nil,virtualKey:key,keyDown:false)!
    d.flags = .maskCommand; u.flags = .maskCommand
    d.post(tap:.cghidEventTap); usleep(30000); u.post(tap:.cghidEventTap)
}
let args=CommandLine.arguments
let display=CGDisplayBounds(CGMainDisplayID())
guard let bounds=window() else { fail("No visible Simulator device window in WindowServer") }
sim.activate(options:[.activateAllWindows,.activateIgnoringOtherApps])
if args[1]=="state" {
    json(["x":bounds.minX,"y":bounds.minY,"w":bounds.width,"h":bounds.height,"displayWidth":display.width,"displayHeight":display.height,"eventAccess":CGPreflightPostEventAccess(),"captureAccess":CGPreflightScreenCaptureAccess()])
} else {
    guard CGPreflightPostEventAccess() else { fail("The native macOS session does not grant event posting") }
    if args[1]=="left" || args[1]=="right" { rotate(args[1]=="left"); exit(0) }
    let n=args.dropFirst(2).compactMap(Double.init)
    guard n.count==6 else { fail("Expected calibrated window and photo position") }
    let expected=CGRect(x:n[0],y:n[1],width:n[2],height:n[3])
    let start=now()
    rotate(true)
    var matched=0.0
    while now()-start<15 {
        if let w=window(),abs(w.width-expected.width)<3,abs(w.height-expected.height)<3,w.width>w.height { matched=now(); break }
        usleep(8000)
    }
    guard matched>0 else { fail("Actual landscape window did not reach the calibrated size") }
    let final=window()!
    let p=CGPoint(x:final.minX+n[4]-expected.minX,y:final.minY+n[5]-expected.minY)
    guard final.contains(p) else { fail("Calibrated point is outside Simulator window") }
    let out=URL(fileURLWithPath:ProcessInfo.processInfo.environment["OUT"]!)
    let marker=out.appendingPathComponent("landscape-frame.json")
    let data=try! JSONSerialization.data(withJSONObject:["x":p.x,"y":p.y,"landscapeWindow":matched])
    try! data.write(to:marker,options:.atomic)
    let signal=out.appendingPathComponent("photo-visible").path
    while !FileManager.default.fileExists(atPath:signal) && now()-matched<22 { usleep(5000) }
    guard FileManager.default.fileExists(atPath:signal) else { fail("No pixel match at the tap point") }
    let visible=now()
    let d=CGEvent(mouseEventSource:nil,mouseType:.leftMouseDown,mouseCursorPosition:p,mouseButton:.left)!
    let u=CGEvent(mouseEventSource:nil,mouseType:.leftMouseUp,mouseCursorPosition:p,mouseButton:.left)!
    d.setIntegerValueField(.mouseEventClickState,value:1);u.setIntegerValueField(.mouseEventClickState,value:1)
    let down=now(); d.post(tap:.cghidEventTap); usleep(48000); u.post(tap:.cghidEventTap)
    json(["rotate":start,"landscapeWindow":matched,"photoVisible":visible,"down":down,"up":now(),"utc":Date().timeIntervalSince1970,"x":p.x,"y":p.y])
}
