// 只操作已打开的系统设置中名称和状态都明确的定位总开关。不处理授权对话框。
import AppKit
import ApplicationServices
import CoreLocation

func enabled() -> Bool { CLLocationManager.locationServicesEnabled() }
let args = CommandLine.arguments
if args.contains("--status") {
    print(enabled() ? "定位服务已开启" : "定位服务已关闭")
    exit(enabled() ? 1 : 0)
}
guard args.contains("--off") else { print("请指定 --status 或 --off"); exit(2) }
guard enabled() else { print("定位服务已经关闭，没有修改。"); exit(0) }

func attribute(_ e: AXUIElement, _ name: String) -> CFTypeRef? {
    var result: CFTypeRef?
    guard AXUIElementCopyAttributeValue(e, name as CFString, &result) == .success else { return nil }
    return result
}
func target() -> AXUIElement? {
    guard let app = NSWorkspace.shared.frontmostApplication,
          app.bundleIdentifier == "com.apple.systempreferences" else { return nil }
    let appRef = AXUIElementCreateApplication(app.processIdentifier)
    AXUIElementSetMessagingTimeout(appRef, 0.7)
    guard let windows = attribute(appRef, "AXWindows") as? [AXUIElement],
          windows.count == 1 else { return nil }
    let labels = ["定位服务", "Location Services", "位置服務", "定位服務"]
    var queue = windows
    var found = [AXUIElement]()
    var index = 0
    while index < queue.count {
        guard queue.count < 1400 else { return nil }
        let item = queue[index]
        index += 1
        let role = attribute(item,"AXRole") as? String ?? ""
        if ["AXSheet","AXDialog"].contains(role) { return nil }
        if ["AXCheckBox","AXSwitch"].contains(role) {
            let names = ["AXTitle","AXDescription"].compactMap { attribute(item,$0) as? String }
            if names.contains(where: {labels.contains($0)}) { found.append(item) }
        }
        if let children = attribute(item,"AXChildren") as? [AXUIElement] {
            queue.append(contentsOf: children)
        }
    }
    guard found.count == 1, let toggle = found.first,
          (attribute(toggle,"AXEnabled") as? NSNumber)?.boolValue == true,
          (attribute(toggle,"AXValue") as? NSNumber)?.intValue == 1 else {return nil}
    return toggle
}

print("即将关闭整台 Mac 的定位服务，会影响地图和「查找」。若出现系统验证，请本人在系统设置中完成。")
let link = "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_LocationServices"
guard let url = URL(string:link), NSWorkspace.shared.open(url) else {
    print("请进入系统设置 → 隐私与安全性 → 定位服务。"); exit(2)
}
var pressed = false
if AXIsProcessTrusted() {
    for _ in 0..<6 {
        Thread.sleep(forTimeInterval: 0.55)
        if !enabled() { break }
        if let toggle = target(), enabled() {
            pressed = AXUIElementPerformAction(toggle,kAXPressAction as CFString) == .success
            break
        }
    }
}
if enabled() {
    print(pressed ? "已请求关闭，请在系统设置确认。" : "未自动操作。请手动关闭页面最上方的定位服务总开关，无需额外授予权限。")
}
for _ in 0..<120 {
    if !enabled() { print("系统已确认定位服务关闭。请在 CCBaga-B 点击「重新实测」。"); exit(0) }
    Thread.sleep(forTimeInterval: 1)
}
print("未确认关闭。请检查系统设置中的总开关。")
exit(1)
