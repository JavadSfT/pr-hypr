# Obsidian desktop design

Obsidian uses near-black gunmetal surfaces, cold steel highlights, compact monospace typography and an industrial turbine hall wallpaper. Its desktop composition follows established Hyprland ricing patterns: coordinated bar, launcher, notifications, terminal, lock screen and shortcuts. HyDE and JaKooLit are structural references, not vendored configurations or copied artwork.

The floating panel pairs an application launcher and recessed workspace rail with a centered clock and a compact system cluster. A thin steel underline marks the active workspace. Launcher and notification surfaces share border, spacing and typography. The wallpaper places its strongest architectural detail on the right, leaving the left side quiet for windows. The VM profile keeps scale at one and uses the preferred output mode by default. A local target can select a supported mode using `VM_DISPLAY_MODE`. The profile disables blur, shadows and animation.

All semantic colors, font size, opacity and corner radius live in themes/default/theme.conf. Native compositor Lua and generated component files consume those tokens. The wallpaper is a declared, checksummed managed asset. Missing background components are started after deployment and during an unchanged initial reconciliation; a reload cannot substitute for starting a missing daemon.

Power actions require an explicit menu selection and confirmation. Locking, screenshots, suspension, reboot and shutdown are never triggered just by applying a theme. Existing user-local compositor overrides remain separate.

References: [HyDE](https://github.com/HyDE-Project/HyDE), [JaKooLit](https://github.com/JaKooLit/Hyprland-Dots). Native behavior is checked against the installed component versions and their upstream documentation rather than copied from older dotfiles.
