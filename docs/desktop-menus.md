# Desktop menus and file manager

## Application launcher

Super+D and Super+Space open the managed Wofi application grid: two to four columns,
64-pixel application icons, a search field and accented selection cards. Desktop
entries come from Wofi's standard XDG application discovery, including installed
applications exported by Flatpak. Icons come from the installed icon theme and
the applications themselves. No application list is hardcoded.

Type to filter, use the arrow keys or Tab to navigate, and press Enter to launch.
Escape dismisses the launcher. Before starting Wofi, the managed Python launcher
queries the focused output and computes final logical-pixel dimensions at 82% of
its width and 64% of its height, including scale and rotation. It passes those
dimensions before the surface is mapped and adjusts the column count to fit.
This avoids Wofi 1.5.3's percentage-size initialization: it initially parses the
percentage as a tiny pixel size, maps the search entry, then resizes on a timer.
No artificial delay, screenshot or compositor opacity workaround is used.
If monitor IPC is unavailable or invalid, a diagnostic reports the fixed 920x600
fallback. Direct use of `apps.conf` also uses these stable pixel dimensions.
Application discovery and icon loading still run through Wofi's native drun mode;
this change removes the initial geometry jump rather than promising instant cold
discovery. Extremely small outputs or large accessibility font scaling may require
additional layout adjustments in `config/wofi/apps.conf.in` and `apps.css.in`.

`apps.conf.in` and `apps.css.in` control the grid. The default Wofi configuration
remains a single-column list for Super+R, shortcut search, and confirmations.
The grid keeps its height stable while filtering, disables wrapped application
labels to avoid row-height jumps, and updates search filtering every 16 ms.

## Session menu

Super+O and Super+Escape open six horizontal cards: Lock, Log out, Suspend,
Power off, Hibernate and Reboot. Arrow keys and Tab select a card; Enter or a
double click activates it. Escape cancels. The highlighted card uses the shared
VOID accent colors. The design follows the supplied card layout with the existing
black/red palette; it does not bundle the reference wallpapers.

Lock is immediate. Every other operation requires a second explicit confirmation,
with Cancel initially selected. Logout, reboot and power off retain the existing
desktop layout save. Suspend and hibernate preserve the session in place.
Hibernate still checks logind support and reports unsupported or failed requests.
The framework never configures swap, resume, polkit permissions or sleep support.
Only explicit selection and confirmation can invoke a power operation.

`power.conf` and `power.css.in` isolate this layout from the application grid.
Wofi returns the original zero-based row number; only the six known selections
map to actions. Display markup is never executed as a command. The transparent
menu follows the existing compositor blur policy, including disabled blur in the
VM profile. No screenshot is captured to produce the background.

## File manager

Super+E opens Thunar through `pr-hypr/thunar/launch.sh`. The managed launcher
applies eight visual preferences through `xfconf-query`: icon view, 150% icon
zoom, a 1100x720 default window, a hidden menubar, a visible statusbar, folders
first, and labels below icons. These preferences are reapplied on each Super+E
launch; existing windows or per-directory settings can retain their current view.
Use Thunar's View menu to change the current view or show the menubar.

The script launches Thunar even when xfconf is missing or a preference cannot be
applied, and reports the skipped/failed setting on stderr. It preserves path
arguments including spaces. It never replaces the xfconf XML channel, bookmarks,
custom actions, file associations or directory contents. `xfconf-query` is supplied
by Thunar's normal xfconf dependency; sync never installs packages.

The generated `gtk-3.0/gtk.css` scopes its colors and controls to Thunar's `.thunar`
window class. Other GTK applications retain their existing styling. An existing
user `gtk.css` is backed up when that exact path is first adopted. Restart Thunar
manually to observe GTK stylesheet changes; deployment does not terminate it.
The file manager remains Thunar, with project-owned configuration and styling.

## Generation, deployment and verification

Edit templates, run `make theme`, then `make check test lint format-check`.
Use the normal `make plan` and authorized `make sync` workflow. The new Thunar
component owns only `~/.config/pr-hypr/thunar/launch.sh`; styling is owned by the
existing GTK component. Power and launcher assets belong to Wofi. Apply all
affected components together so keybindings and their managed resources agree.

Documentation checks use the Arch [Wofi configuration manual](https://man.archlinux.org/man/wofi.5.en),
[Wofi modes manual](https://man.archlinux.org/man/wofi.7.en), and upstream Thunar
[preferences](https://github.com/xfce-mirror/thunar/blob/master/thunar/thunar-preferences.c)
and [window implementation](https://github.com/xfce-mirror/thunar/blob/master/thunar/thunar-window.c).
They verify supported options and the CSS scope separately from local isolated
tests. Native Wofi/GTK rendering, icon availability, small-output layout and live
Hyprland behavior require visual review in an authorized target session. Automated
tests mock power commands and never lock, sleep, reboot or shut down a machine.
