# Afton browser evidence captures

These 14 files are native screenshots of the committed local viewers and their recorded data. They were captured on 2026-12-03 UTC (December 2 America/Chicago), after the original experiments. They are not new physics, reconstruction or field runs, and have not been composited or edited after capture. The JPEG preview was encoded directly by the browser screenshot API.

Source repository: https://github.com/pwdel/autonomous-crawler-lab

Displayed source commit: `9e0f53192119d2844959c702a6245ba31956e42b`. The 12 viewer HTML/JS/CSS files were byte-checked against that commit after capture. Exact capture timestamps, file SHA-256 values, source page paths, viewport dimensions and context are in `capture-manifest.json`. The integration owner serializes registry changes; `visuals-proposal.json` proposes screenshot metadata for stages 030–034.

## Capture runtime and isolation

Playwright 1.65.2 controlled a separate headless Chromium 159.0.8154.6 with a fresh temporary profile. Desktop viewport 1440×1100; mobile emulation 390×844, touch enabled. WebGL used ANGLE SwiftShader with `--use-angle=swiftshader` and `--enable-unsafe-swiftshader`. Mobile emulation checks responsive rendering; it does not establish physical mobile-device performance. No user Chrome profile was accessed.

Initial CUA discovery reported no browser surfaces and denied native Chrome app access. The isolated local test-browser fallback was explicitly assigned. Its first sandbox launch failed at macOS MachPort bootstrap; the subsequent scoped escalation succeeded. An initial harness-only lens prototype-observation check found no observations because Three.js uses an instance-owned render method; no mission screenshot was taken from that attempt. The resumed harness inspected the unmodified animation closure with Chromium Debugger and resumed it before screenshots. App source was never patched or intercepted.

## Operated and inspected

- Route and camera: Next, first/last identity, source-frame seek and 4× timed playback. Restored frame 61 (zero-based; source photo 62/122 at 122 seconds). Camera native dimensions verified 1024×768, 640×480, 320×240; all three loaded the same source identity.
- Terrain: station index 120 via actual range control (60.0 m, 27.5% five-metre grade); steepest-window control 29.1%; raw GPS overlay off/on. The current page has no station query-parameter implementation; selection is recorded in capture context.
- Reconstruction: selected component 1 (4 cameras, 78 points), recovered camera selection, frusta off/on, point size 6, reprojection-error coloring and an orbit drag. Native canvas image changed after orbit. Components retain independent arbitrary coordinates.
- Mission: source frame 375, first and last trajectory states, seek and Play advancing 375 → 391; Whole route and Follow rover yielded different actual renders; photographic corridor toggle changed the render. Restored frame 375 and follow view. Native camera position/direction/up matched the exported row within 1e-8. Both camera proxy meshes had layer mask 4; the modeled lens camera used mask 1, so these two parts were excluded from its render.
- Mobile route and mission: images/canvases loaded and no horizontal overflow. Mobile route Next and seek operated; mission Follow rover operated.

All 14 screenshots were opened and visually inspected with the image viewing tool. Third-person CAD rover, nonblank broad DEM lens surface, separate source photograph, clear source limits, mobile stacking and below-fold terrain figures were visible. Zero browser console errors and zero failed network requests were recorded. The only warnings concerned software GPU ReadPixels stalls during actual canvas screenshots.

## Files

`route-desktop.png`, `camera-desktop.png`, `terrain-desktop.png`, `reconstruction-desktop.png`, `mission-desktop.png`: desktop viewports.

The corresponding `*-fullpage.png` files preserve each whole page. `route-mobile.png` and `mission-mobile.png` preserve full pages at mobile width. `mission-mobile-viewport.png` starts at the rover canvas. `mission-preview.jpg` starts at the desktop canvas section, preserving the rover, modeled lens, photograph and playback controls for the homepage preview.

`capture-runner.cjs` is the exact final harness. Its local absolute paths record this execution environment; reuse requires adjusting the repository/module locations and source commit deliberately. With the local preview running, the final mission/mobile resume command was:

```sh
RESUME_CAPTURE=mission PLAYWRIGHT_BROWSERS_PATH=/private/tmp/afton-browser/browsers node /private/tmp/afton-browser/capture.cjs
```

The initial successful browser run used the same command without `RESUME_CAPTURE=mission` and captured the route/camera/terrain/reconstruction pages. No original-image archive was uploaded.
