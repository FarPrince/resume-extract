pragma Singleton
import QtQuick
import ResumeCopier.Accent

// Material 3 Expressive design tokens: tonal color roles (light/dark),
// large shape scale, and emphasized type. Follows the system color scheme, and the
// color roles are generated from the desktop accent color (src/palette.py).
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

    // --- color roles (tonal palettes from the accent; see src/palette.py)
    readonly property var roles: dark ? Accent.dark : Accent.light
    readonly property color primary: roles.primary
    readonly property color fgPrimary: roles.fgPrimary
    readonly property color primaryContainer: roles.primaryContainer
    readonly property color fgPrimaryContainer: roles.fgPrimaryContainer
    readonly property color secondaryContainer: roles.secondaryContainer
    readonly property color fgSecondaryContainer: roles.fgSecondaryContainer
    readonly property color tertiary: roles.tertiary
    readonly property color tertiaryContainer: roles.tertiaryContainer
    readonly property color fgTertiaryContainer: roles.fgTertiaryContainer
    readonly property color surface: roles.surface
    readonly property color fgSurface: roles.fgSurface
    readonly property color fgSurfaceVariant: roles.fgSurfaceVariant
    readonly property color surfaceContainerLowest: roles.surfaceContainerLowest
    readonly property color surfaceContainerLow: roles.surfaceContainerLow
    readonly property color surfaceContainer: roles.surfaceContainer
    readonly property color surfaceContainerHigh: roles.surfaceContainerHigh
    readonly property color surfaceContainerHighest: roles.surfaceContainerHighest
    readonly property color outline: roles.outline
    readonly property color outlineVariant: roles.outlineVariant
    readonly property color inverseSurface: roles.inverseSurface
    readonly property color inverseOnSurface: roles.inverseOnSurface
    readonly property color error: dark ? "#FFB4AB" : "#BA1A1A"
    readonly property color errorContainer: dark ? "#93000A" : "#FFDAD6"
    readonly property color fgErrorContainer: dark ? "#FFDAD6" : "#410002"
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
