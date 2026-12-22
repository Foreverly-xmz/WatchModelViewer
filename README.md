# Watch Model Viewer (Orbit)

On the watch the app is called **Orbit**, with a gold cube-and-ring icon (drawn by
`tools/make_icon.py`). An Apple Watch app that shows a Blockbench model full screen. Drag to rotate, turn the
Digital Crown to zoom, double-tap to reset. When you open the app, it checks for a newer
model that your Mac published and downloads it only if it changed.

```
 Blockbench ──Export OBJ──▶ ./publish-model ──git push──▶ GitHub (public repo)
                              (convert + latest.json)          │
                                                               ▼
                                     Apple Watch app ◀── downloads latest.json, then the model
```

## What's in this folder

| Path | What it is |
|---|---|
| `WatchModelViewer.xcodeproj` | The Xcode project. Double-click to open. |
| `WatchModelViewer/` | The watch app's Swift code, icon and the bundled sample model. |
| `publish-model` | The one command you run to publish a model. |
| `tools/publish_model.py` | Converts Blockbench OBJ → `.watchmodel.json` and updates `latest.json`. |
| `tools/make_sample.py` | Rebuilds the sample robot and the app icon. |
| `published/` | What the watch downloads: `latest.json` and `models/`. |
| `samples/robot/` | A sample in the same shape as a Blockbench OBJ export. |

## Why a custom model file?

SceneKit on the watch cannot open OBJ, glTF or USDZ files. The library that does that on
iPhone and Mac (Model I/O) doesn't exist on watchOS. So the Mac script turns Blockbench's
OBJ + MTL + PNG into one small JSON file holding the triangles and the PNG textures. The
watch builds the 3D geometry straight from it, with **nearest-neighbor** filtering so the
pixel art stays sharp. You don't need Blender, Reality Converter or any installs. The
script uses only the Python that ships with macOS.

---

## 1. One-time setup on your Mac

### 1a. Install Xcode
Install Xcode from the Mac App Store, open it once, and let it install the extra
components it asks for. When it asks which platforms you want, tick **watchOS**. (If you
miss that, use **Xcode > Settings… > Components** and click **Get** next to watchOS.)

### 1b. Add your Apple ID to Xcode
1. **Xcode > Settings… > Accounts**.
2. Click **+** at the bottom left, choose **Apple Account**, and sign in.
3. You'll see a team called **"Your Name (Personal Team)"**. That's the free account.

### 1c. Open the project and pick your team
1. Double-click `WatchModelViewer.xcodeproj`.
2. In the left sidebar click the blue **WatchModelViewer** icon at the very top.
3. In the middle, under **TARGETS**, click **WatchModelViewer**, then the
   **Signing & Capabilities** tab.
4. Make sure **Automatically manage signing** is ticked, and set **Team** to your
   Personal Team.
5. If it complains the bundle identifier is taken, change
   `com.marcusmatthews.WatchModelViewer` to anything unique, e.g. add your initials.

### 1d. Get the watch ready for development
1. Your iPhone must be paired with the watch, and both should be unlocked, on the same
   Wi-Fi as the Mac. Plug the iPhone into the Mac with a cable the first time, and tap
   **Trust** on the iPhone.
2. Turn on Developer Mode on the iPhone: **Settings > Privacy & Security > Developer
   Mode**, switch on, restart when asked.
3. On the watch: **Settings > Privacy & Security > Developer Mode**, switch on, restart.
   (This menu only appears after Xcode has seen the watch once. If it's missing, do step 2
   below first, then come back.)
4. In Xcode open **Window > Devices and Simulators**. Your watch should appear under the
   iPhone. The first connection can take several minutes while Xcode "prepares" the watch.
   Leave the watch on its charger and unlocked.

## 2. Run it on the watch (Phase 1)

1. At the top of the Xcode window, click the device menu (next to the ▶ button) and pick
   your Apple Watch.
2. Press **▶** (or **⌘R**).
3. The first time, the watch may say the developer isn't trusted. On the iPhone go to
   **Settings > General > VPN & Device Management**, tap your Apple ID, then **Trust**.
4. You should see **Bolt the robot**. Drag to rotate, turn the Crown to zoom,
   double-tap to reset.

No watch handy? Pick an **Apple Watch Series … (40mm)** simulator instead. In the
simulator, drag with the mouse to rotate, and scroll on the trackpad to act as the Crown.

### Free account limits (no $99/yr membership)
- The app **stops opening after 7 days**. Just press ▶ in Xcode again to reinstall. Your
  downloaded model is kept.
- At most **3 of your own apps** installed per device at once, and a limited number of new
  bundle IDs per week. Don't keep changing the bundle identifier.
- No TestFlight, App Store, push notifications or some capabilities. **None of these are
  needed for this app.**

A paid membership ($99/yr) gives you **1-year** installs, TestFlight (install without
Xcode), and the App Store. Worth it only if the 7-day reinstall gets annoying.

## 3. Hosting setup (one time, for Phases 3–4)

Models are hosted free on GitHub. The repo must be **public** so the watch can download
without a password. Anyone with the link could see your published models.

1. Create a new repository at <https://github.com/new>, named **`WatchModelViewer`**,
   set to **Public**, with no README (this folder already has one).
2. In Terminal:
   ```sh
   cd ~/Projects/WatchModelViewer
   chmod +x publish-model tools/*.py   # makes the publish command runnable
   git init -b main
   git add .
   git commit -m "Watch model viewer"
   git remote add origin https://github.com/Foreverly-xmz/WatchModelViewer.git
   git push -u origin main
   ```
   If git asks you to log in, the easiest route is to install the GitHub CLI
   (`brew install gh`) and run `gh auth login` once. Your login is stored in the macOS
   Keychain, **not in this folder**, so nothing secret ever goes into the repo.
3. The watch reads
   `https://raw.githubusercontent.com/Foreverly-xmz/WatchModelViewer/main/published/latest.json`.
   If you use a different user or repo name, change `manifestURL` in
   `WatchModelViewer/Config.swift` and run the app again from Xcode.

## 4. Publishing a model (every time)

1. In Blockbench: **File > Export > Export OBJ Model**. Save it into an empty folder.
   You get `name.obj`, `name.mtl` and the texture `.png` files.
2. In Terminal:
   ```sh
   cd ~/Projects/WatchModelViewer
   ./publish-model ~/Desktop/my-export/name.obj --name "My Model"
   ```
   (You can also pass the folder instead of the `.obj` file.)
3. Open the app on the watch (or just keep it open). While it's on screen it checks every
   3 seconds, and the new model usually appears within about a minute of the push, with a
   green "New: <name>" banner. It asks GitHub's API (always fresh) about once a minute, which
   keeps it under GitHub's free limit of 60 questions an hour, and checks the raw file
   (cached for up to 5 minutes) in between.

Useful extras:
- `./publish-model … --no-push` updates `published/` but doesn't upload, so you can look first.
- `python3 tools/publish_model.py convert name.obj` only converts and prints any warnings.
- Publishing the exact same model twice does nothing, and the watch never re-downloads a
  version it already has.

For Claude Code / Codex: the publish step is
`./publish-model <path to .obj or export folder> [--name "Name"]`. It exits non-zero
with a plain-English `error:` line on failure.

## How the app behaves

- **Opening the app** shows the saved model instantly, then checks `latest.json`.
- **New version?** It downloads the model, checks its size, makes sure it decodes, then
  saves it. A broken download never replaces a good model.
- **Offline?** It keeps the saved model and shows "Offline. Showing the saved model."
  Tap the message to hide it.
- **Nothing saved yet?** It shows the bundled sample. To get a "No model yet" screen
  instead, set `useBundledSampleAsFallback = false` in `Config.swift`.
- The watch downloads over Wi-Fi or through the paired iPhone's connection, and over
  cellular if your watch has it. No code changes needed.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Failed to register bundle identifier" | Change the bundle identifier (step 1c.5). |
| "Could not launch… untrusted developer" | iPhone: Settings > General > VPN & Device Management > Trust. |
| App won't open after a week | Free account limit. Press ▶ in Xcode again. |
| Watch stuck on "Preparing…" in Xcode | Keep the watch unlocked and on the charger, iPhone and Mac on the same Wi-Fi. Restart all three if it's still stuck after 10 minutes. |
| Watch keeps showing the old model | The watch is probably offline: keep the iPhone nearby with Bluetooth on, or put the watch on Wi-Fi. Check `published/latest.json` on github.com changed. |
| "Nothing published yet." | The URL in `Config.swift` doesn't match your repo, or the repo is private. |
| Texture looks upside-down or scrambled | Tell Claude. The converter flips the texture's V coordinate, and that's a one-line change in `tools/publish_model.py`. |
| Texture looks blurry | It shouldn't. Filtering is set to nearest in `ModelScene.swift` (`makeMaterial`). |
| `error: … is not an .obj file` | Export with **Export OBJ Model**, not glTF or the `.bbmodel` project file. |
| `git push failed` | Run `git push` yourself in Terminal to see the message. Usually it means you need to log in (`gh auth login`). |

## Later ideas (not built yet)
The code leaves room for these:
- **Circle markup**: add an overlay in `ModelViewer.swift` (there's a comment where it goes).
- **Model list**: publish several entries in `latest.json`, add a picker.
- **Complication / shortcut** to open the viewer fast.
