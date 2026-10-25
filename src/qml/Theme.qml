pragma Singleton
import QtQuick

// Material 3 Expressive design tokens: tonal color roles (light/dark),
// large shape scale, and emphasized type. Follows the system color scheme.
QtObject {
    // "system" follows the desktop color scheme; "dark" / "light" force one.
    property string mode: {
        var args = Qt.application.arguments
        for (var i = 0; i < args.length; i++)
            if (args[i] === "--theme=dark" || args[i] === "--theme=light")
                return args[i].substring(8)
        return "system"
    }
    readonly property bool dark: mode === "dark" || (mode === "system" && Qt.styleHints.colorScheme === Qt.ColorScheme.Dark)

    // --- color roles
    readonly property color primary: dark ? "#B8C3FF" : "#4355B9"
    readonly property color fgPrimary: dark ? "#07218A" : "#FFFFFF"
    readonly property color primaryContainer: dark ? "#2B3EA3" : "#DDE1FF"
    readonly property color fgPrimaryContainer: dark ? "#DDE1FF" : "#00164E"
    readonly property color secondaryContainer: dark ? "#424659" : "#DFE1F9"
    readonly property color fgSecondaryContainer: dark ? "#DFE1F9" : "#171B2C"
    readonly property color tertiary: dark ? "#F0B4E4" : "#8E4585"
    readonly property color tertiaryContainer: dark ? "#723471" : "#FFD7F5"
    readonly property color fgTertiaryContainer: dark ? "#FFD7F5" : "#38003A"
    readonly property color surface: dark ? "#121318" : "#FBF8FF"
    readonly property color fgSurface: dark ? "#E4E1E9" : "#1B1B21"
    readonly property color fgSurfaceVariant: dark ? "#C7C5D0" : "#46464F"
    readonly property color surfaceContainerLowest: dark ? "#0D0E13" : "#FFFFFF"
    readonly property color surfaceContainerLow: dark ? "#1B1B21" : "#F5F2FA"
    readonly property color surfaceContainer: dark ? "#1F1F25" : "#EFEDF4"
    readonly property color surfaceContainerHigh: dark ? "#292A2F" : "#E9E7EF"
    readonly property color surfaceContainerHighest: dark ? "#34343A" : "#E4E1E9"
    readonly property color outline: dark ? "#918F9A" : "#777680"
    readonly property color outlineVariant: dark ? "#46464F" : "#C7C5D0"
    readonly property color error: dark ? "#FFB4AB" : "#BA1A1A"
    readonly property color errorContainer: dark ? "#93000A" : "#FFDAD6"
    readonly property color fgErrorContainer: dark ? "#FFDAD6" : "#410002"
    readonly property color inverseSurface: dark ? "#E4E1E9" : "#303036"
    readonly property color inverseOnSurface: dark ? "#303036" : "#F2EFF7"
    readonly property color scrim: "#000000"

    // --- shape scale (dp)
    readonly property int cornerS: 8
    readonly property int cornerM: 14
    readonly property int cornerL: 20
    readonly property int cornerXL: 28

    // --- type scale: expressive uses heavier weights
    readonly property int displaySmall: 30
    readonly property int headlineSmall: 20
    readonly property int titleMedium: 16
    readonly property int bodyMedium: 14
    readonly property int labelLarge: 14
    readonly property int labelSmall: 12
    readonly property int weightEmphasized: Font.Bold
    readonly property int weightMedium: Font.Medium

    // --- motion (expressive springs)
    readonly property real springStiffness: 4.2
    readonly property real springDamping: 0.30
}
