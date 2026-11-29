import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    property string permissionMode: "sandbox"
    property string mindStatus: "idle"
    property string activeProvider: "local"
    property string activeModel: ""
    property int pendingApprovals: 0
    property int runningJobs: 0
    property bool connected: false

    preferredRepresentation: fullRepresentation

    function httpJson(method, url, bodyObj, cb) {
        var xhr = new XMLHttpRequest()
        xhr.open(method, url, true)
        xhr.setRequestHeader("Accept", "application/json")
        if (bodyObj !== null && bodyObj !== undefined) {
            xhr.setRequestHeader("Content-Type", "application/json")
        }
        xhr.onreadystatechange = function() {
            if (xhr.readyState === XMLHttpRequest.DONE) {
                if (xhr.status >= 200 && xhr.status < 300) {
                    try {
                        cb(true, xhr.responseText ? JSON.parse(xhr.responseText) : {})
                    } catch (e) {
                        cb(true, {})
                    }
                } else {
                    cb(false, {})
                }
            }
        }
        xhr.send(bodyObj !== null && bodyObj !== undefined ? JSON.stringify(bodyObj) : null)
    }

    function pollState() {
        httpJson("GET", "http://127.0.0.1:9002/v1/health", null, function(ok, data) {
            if (ok && data) {
                root.connected = true
                root.permissionMode = data.permission_mode || root.permissionMode
                root.mindStatus = data.mind_status || "idle"
                root.activeProvider = data.active_provider || "offline"
                root.activeModel = data.active_model || ""
                root.pendingApprovals = data.pending_approvals || 0
            } else {
                root.connected = false
            }
        })
        httpJson("GET", "http://127.0.0.1:9001/v1/jobs", null, function(ok, data) {
            if (ok && data && data.jobs) {
                var count = 0
                for (var i = 0; i < data.jobs.length; i++) {
                    if (data.jobs[i].status === "running") count++
                }
                root.runningJobs = count
            }
        })
    }

    function switchMode(newMode) {
        root.permissionMode = newMode
        httpJson("POST", "http://127.0.0.1:9001/v1/permission", { "mode": newMode }, function() {
            pollState()
        })
    }

    function triggerSession(path) {
        httpJson("POST", "http://127.0.0.1:9003" + path, {}, function() {})
    }

    Timer {
        interval: 2200
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: root.pollState()
    }

    fullRepresentation: Item {
        implicitWidth: mainRow.implicitWidth + 10
        implicitHeight: 30
        Layout.minimumWidth: mainRow.implicitWidth + 10
        Layout.preferredWidth: mainRow.implicitWidth + 10
        Layout.fillHeight: true

        RowLayout {
            id: mainRow
            anchors.centerIn: parent
            spacing: 7

            // Running background jobs pill (e.g. aria2c downloads)
            Rectangle {
                visible: root.runningJobs > 0
                height: 24
                width: jobsText.implicitWidth + 16
                radius: 12
                color: "#eff6ff"
                border.color: "#93c5fd"
                border.width: 1

                Text {
                    id: jobsText
                    anchors.centerIn: parent
                    text: "⚡ " + root.runningJobs + " 任务"
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    color: "#1d4ed8"
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.triggerSession("/open/control?tab=jobs")
                }
            }

            // Live AI Status Pill (clicks into Ciel AI Control Center)
            Rectangle {
                id: statusPill
                height: 24
                width: statusRow.implicitWidth + 18
                radius: 12
                color: {
                    if (!root.connected || root.permissionMode === "off") return "#f1f5f9"
                    if (root.pendingApprovals > 0) return "#fffbeb"
                    if (root.mindStatus === "acting" || root.mindStatus === "observing") return "#e0f2fe"
                    if (root.activeProvider === "cloud" || root.activeProvider === "local") return "#ecfdf5"
                    return "#f1f5f9"
                }
                border.color: {
                    if (!root.connected || root.permissionMode === "off") return "#cbd5e1"
                    if (root.pendingApprovals > 0) return "#f59e0b"
                    if (root.mindStatus === "acting" || root.mindStatus === "observing") return "#38bdf8"
                    if (root.activeProvider === "cloud" || root.activeProvider === "local") return "#6ee7b7"
                    return "#cbd5e1"
                }
                border.width: 1

                RowLayout {
                    id: statusRow
                    anchors.centerIn: parent
                    spacing: 5

                    Rectangle {
                        width: 7
                        height: 7
                        radius: 4
                        color: {
                            if (!root.connected || root.permissionMode === "off") return "#94a3b8"
                            if (root.pendingApprovals > 0) return "#d97706"
                            if (root.mindStatus === "acting" || root.mindStatus === "observing") return "#0284c7"
                            return "#059669"
                        }
                    }

                    Text {
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        color: {
                            if (!root.connected || root.permissionMode === "off") return "#64748b"
                            if (root.pendingApprovals > 0) return "#92400e"
                            if (root.mindStatus === "acting" || root.mindStatus === "observing") return "#0369a1"
                            return "#065f46"
                        }
                        text: {
                            if (!root.connected) return "连接 Ciel…"
                            if (root.permissionMode === "off") return "AI 已关闭"
                            if (root.pendingApprovals > 0) return root.pendingApprovals + " 项待审批"
                            if (root.mindStatus === "acting") return "Ciel 执行中"
                            if (root.mindStatus === "observing") return "Ciel 观察中"
                            if (root.activeProvider === "cloud") {
                                var parts = root.activeModel.split("/")
                                var shortName = parts[parts.length - 1]
                                if (shortName.length > 14) shortName = shortName.slice(0, 14)
                                return "云端就绪 · " + shortName
                            }
                            if (root.activeProvider === "local") return "本地小核就绪"
                            return "离线"
                        }
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.triggerSession("/open/control")
                }
            }

            // 3-Way Hardware-Enforced Segmented Permission Switcher (关闭 | 沙箱 | 全部)
            Rectangle {
                height: 24
                width: permRow.implicitWidth + 4
                radius: 12
                color: "#e6edf6"
                border.color: "#cbd5e1"
                border.width: 1

                RowLayout {
                    id: permRow
                    anchors.centerIn: parent
                    spacing: 2

                    Repeater {
                        model: [
                            { key: "off",     label: "关闭", activeColor: "#475569" },
                            { key: "sandbox", label: "沙箱", activeColor: "#047857" },
                            { key: "full",    label: "全部", activeColor: "#b45309" }
                        ]

                        Rectangle {
                            required property var modelData
                            readonly property bool isActive: root.permissionMode === modelData.key
                            height: 20
                            width: modeLbl.implicitWidth + 14
                            radius: 10
                            color: isActive ? "#ffffff" : "transparent"

                            Text {
                                id: modeLbl
                                anchors.centerIn: parent
                                text: modelData.label
                                font.pixelSize: 12
                                font.weight: isActive ? Font.Bold : Font.Medium
                                color: isActive ? modelData.activeColor : "#475569"
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.switchMode(modelData.key)
                            }
                        }
                    }
                }
            }

            // ⌘K Spotlight Button
            Rectangle {
                height: 24
                width: 34
                radius: 8
                color: cmdkArea.containsMouse ? "#e0f2fe" : "#ffffff"
                border.color: cmdkArea.containsMouse ? "#38bdf8" : "#cbd5e1"
                border.width: 1

                Text {
                    anchors.centerIn: parent
                    text: "⌘K"
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    color: cmdkArea.containsMouse ? "#0369a1" : "#334155"
                }

                MouseArea {
                    id: cmdkArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.triggerSession("/toggle/spotlight")
                }
            }
        }
    }
}
