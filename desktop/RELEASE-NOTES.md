# Windows 2.5.4 RC 1

AirCursor opens valid Windows-encoded preferences, including UTF-8 with a byte-order mark and UTF-16. If preferences are empty or damaged, startup now offers to keep the original file and open with fresh preferences. Cancelling leaves the file in place. The separate workspace authentication file remains protected.

# Windows 2.5.3 RC 1

Settings → Performance can switch from a manual profile back to Automatic. Changes in the memory policy now schedule an idle-tab check in an already-open Air Browser. Returning to Windows clears the visible connection report even after a check that retained the current settings. The connection dialog reports an unknown power source as unavailable. The last second of the countdown uses the singular caption.

# Windows 2.5.2 RC 1

**Enable Air macOS** starts a nonblocking 30-second resource check after the Windows recovery watchdog is ready. The progress window shows actual CPU, available RAM and power readings. When measurements justify it, AirCursor reduces its own effects, polling and memory use to leave resources for foreground applications. The result is temporary. Return to Windows, locking or exiting clears it. Existing manual preferences take priority.

# Windows 2.5.1 RC 1

AirCursor loads the contents of Spotlight, the launcher, Control Center and Overview when opened and releases them on dismissal. Installed application icons load off the interface thread. The launcher queries the native Windows AppsFolder directly, with Get-StartApps as a fallback. Files skips Windows lookups for custom folder icons that it already draws itself. Automatic low-memory mode now applies to Windows computers with up to 4 GiB of RAM or 1.5 GiB or less available. Saved applications remain available in the Dock, and an explicit low-memory preference takes priority.

# Windows 2.5.0 RC 1

The workspace adds a licensed Sand Harbor photograph, a transparent desktop menu bar, Regular, Clear and Tinted glass, local wallpaper and icon import, installed application icons, and an Air Browser start page that follows the selected desktop scene. Existing saved wallpaper selections take precedence. AirCursor can open directly or require an optional master passphrase and authenticator protected by the signed-in Windows account. Desktop mode retains its independent recovery program and emergency shortcut.

The Windows build compares this candidate against 2.4.1 RC 1 on the same runner. The release includes the installer, screenshots, raw measurements and recording when native verification succeeds. Physical Wi-Fi, sleep, display adapters and constrained-memory devices require hardware validation.

# Windows 2.3.0 release candidate

Air Browser can now run from Windows Start alongside the desktop, with an independent user profile. Blank tabs reuse the same scaled wallpaper. Air AI adds local app-launch plans with approval, Word and PowerPoint text attachments, project-directory context, collapsible model controls and optional warm Qwen3 sessions. The Files video editor offers keyframe-based stream copy for compatible input codecs.

# Windows 2.2.2

- Air Browser groups writes when switching between loaded tabs. With Memory Saver enabled, eligible background pages can unload earlier when ten or more tabs are loaded. The browser keeps the current page, downloads and pages Chromium needs active.
- Air AI appends replies to the existing transcript. The Air AI start screen offers direct access to the existing lightweight Qwen3 0.6B setup through Ollama.
- Files loads previews in the background. Photo exports with a smaller requested size can decode at the requested output scale before rotation.
- AirCursor starts its first statistics sample after showing the workspace, draws glass with less wallpaper resampling, and briefly reuses the Windows Start catalog for repeat app lookups. Air Store invalidates the catalog after a package change.
- Native Wi-Fi checks early hotspot association sooner and gives the connected adapter time to obtain a route before reporting the result. AirCursor starts automatic failover monitoring when a hotspot is saved and automatic switching is on.

# Windows 2.2.1

- Restoring the workspace keeps saved browser tabs available and defers Chromium startup until you open the browser or ask to load a page.
- Browser lifecycle checks react to tab and window changes. Eligible tabs pause when minimized and release their renderer resources after closing the browser.
- AirCursor pauses desktop statistics and native window scans when another app is active. Hotspot traffic checks and the phone receiver continue working according to their settings.
- The Performance profile uses simpler glass and samples telemetry less frequently.

# Windows 2.2.0

- Opens in full-screen mode with a visible **Exit desktop** action, F11, and a windowed startup preference.
- Hotspot, Connected phone, and Performance share the Settings sidebar. Quick controls open the relevant Settings page.
- Air AI adds projects, selected-text connectors and persistent one-time or daily local Ollama prompts. Scheduled results appear in the selected project’s chats while AirCursor and Ollama are running and Windows is unlocked.
- AirBoost samples CPU counters without a blocking sampling sleep and refreshes Settings controls when the window is visible.

# Windows 2.1.0

- The installer ships the Qt runtime that AirCursor uses. It removes Qt development tools, unused optional modules and Chromium debug resources. Upgrades remove those known obsolete files from the installed runtime and retain the user profile.
- Air AI offers optional lightweight local chat through Ollama and Qwen3 0.6B. The model downloads with approval, runs offline after setup and unloads between requests. Shorter context and response budgets trade longer chat recall for lower resource use.
- The Windows install test checks the actual size before and after the upgrade and verifies the packaged browser and PDF support. See the release verification archive for measured sizes.

# Windows 2.0.0

- Consolidates the five Windows previews into one release.
- Opens directly in the signed-in Windows session. The workspace and phone input pause when Windows locks or suspends.
- Adds an original illuminated cursor icon for the app, Start menu, taskbar, installer and workspace.
- Air Store includes 86 package entries and 18 curated PC-game links for Steam and Epic Games, including Marvel’s Spider-Man, Battlefield, Fortnite and open-world titles.
- Carries over saved settings and the existing Android download for the repository’s Latest release links.

# AirCursor Windows 2.0 development preview

The Windows frontend now uses Qt Quick for the desktop and authentication, native Qt windows for productivity apps, and Qt WebEngine for web content. AirCursor's fjord wallpaper, app artwork and glass surfaces are original project assets. Android, Ubuntu and protocol v1 remain compatible.

- The phone hotspot manager verifies association and internet access through the selected native WLAN adapter, listens for WLAN changes, retries with backoff, reports captive-portal and DNS conditions, and defers automatic switching during active transfers.
- Lock, disconnect and receiver takeover release held inputs. A pending handshake belongs to its original listener. The receiver accepts on-link IPv4 peers, uses a six-digit pairing code and retains protocol rate limiting.
- A compact desktop menu bar and magnifying Dock provide access to Files, Browser, Store, AI, Spotlight, window overview and Windows integration. AirCursor-managed windows have traffic-light controls, resize handles, keyboard snapping and two workspaces.
- AirBoost supplies five application-level profiles, network traffic rates, process sampling and on-demand GPU information. Appearance, clipboard history, browser-history indexing and regular-Wi-Fi return are configurable.
- The installer bundles the Windows x64 runtime under the current user. Existing password hashes migrate on successful sign-in. Uninstallation preserves workspace data.

See the verification report for measurements, platform coverage and outstanding hardware checks. This preview has no production release tag.

## Productivity and security audit update

- Connected Store search results to package actions and registered Windows launches. Added an explicitly approved disposable-runner lifecycle check.
- Connected completed browser downloads to file opening and installer review. Added publisher hash comparison and protected the reviewed file from concurrent writes.
- Added system file clipboard formats, Open With, folder creation, photo export and FFmpeg video trimming.
- Added custom compatible AI endpoints with endpoint-specific credentials, conversation management and local memory information. Tested a real local inference round trip.
- Added indexed Spotlight file results, a navigable calendar widget, and restoration of window geometry, active workspace and folder tabs.
- Added an optional phone authenticator with one-time recovery and retained the original phone-input protocol. Control Center now counts Windows input rejections separately.

## Windows authentication update

- New and changed master passwords require 15 characters and use 900,000 PBKDF2-SHA256 iterations. Existing hashes migrate after a successful sign-in.
- Google and Microsoft Authenticator enrollment uses a locally generated QR code and confirmation. The lock screen accepts an authenticator code as an alternative, and enrollments can also require both credentials. Eight one-time recovery codes can be rotated.
- Trusted Windows sign-in tickets expire after eight hours and use DPAPI. AirCursor locks and revokes trust on idle timeout, Windows session lock and sleep.

## Windows responsiveness update

- Dock icons animate over a stable glass background. Glass sampling runs asynchronously and reuses stable textures.
- System telemetry runs off the UI thread. Layout saves are coalesced, and changing a Windows window title no longer rebuilds the Dock when its entries stay the same.
- Phone discovery refreshes its address after Wi-Fi, hotspot and USB tethering changes. Pairing and remote input work over a reachable local network without internet access.
- The Windows receiver keeps fractional motion and skips input for unchanged cursor positions. Virtual-screen coordinates target the center of each pixel.

## Windows browser and catalog update

- Restored browser tabs load on selection. Air Browser starts Chromium on demand, pauses eligible idle pages, can unload them with the optional Memory Saver, and uses an opaque native browser window to reduce whole-window compositing.
- Saved tab selection and order persist. Background navigation preserves text entered in the address bar. Localhost addresses and explicit ports work in the address bar.
- Downloads are a toolbar action with recent completed downloads, progress, cancel and open controls. Installer launches use the Windows application association or signature review, and downloads preserve the Windows internet-zone marker.
- Air Store offers new game, launcher and creative entries, app artwork and Microsoft Store search through winget.

## Windows 2.3.1

- Added an automatic low-memory mode for Windows PCs with up to 2 GiB of reported RAM and a manual setting for other PCs.
- AirCursor now registers its full-screen workspace and active app panels with the Windows taskbar. F11 and switching to a Windows app return normal taskbar behavior.

## Windows 2.3.2

- Added optional full-screen startup at Windows sign-in.
- Added **Switch to Windows** and **Ctrl+Alt+Shift+A** to move between the Windows desktop and the open AirCursor workspace.

## Windows 2.4.0

- Added an opt-in Air macOS desktop mode with a reversible visual takeover and an independent watchdog.
- Refined the Dock, search result groups, Files toolbar, and browser start page using the supplied visual references.
- Expanded Air Store with Windows applications and official listings for additional PC games.
- Added management for compatible unpacked Chromium extensions in the regular browser profile.
