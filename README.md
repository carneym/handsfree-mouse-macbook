# Handsfree Mouse

Control a desktop pointer with small head turns and nods using a **Seeed Studio XIAO nRF52840 Sense** mounted on glasses or an ear clip. The desktop app connects over USB or Bluetooth, guides calibration, and provides dwell or mouth-sound clicking, scrolling and gesture controls.

The current desktop app is named **Head Mouse**. This repository is **Handsfree Mouse**; the existing app name, Bluetooth device name and saved-settings paths are retained for compatibility.

## Project status

- **Working:** macOS app, XIAO USB/Bluetooth sensor firmware, guided calibration, pointer movement, clicking, dragging, scrolling and gestures.
- **Linux source port:** desktop setup window with USB, Bluetooth via BlueZ and pointer control via uinput. See [Linux setup](#run-on-linux).
- **Current app release:** 1.4.0, packaged for **Apple silicon Macs running macOS 14 or later**.
- **Included:** browser simulator, an optional arcade practice game and prototype glasses-mount enclosure files.
- **Planned:** direct Bluetooth mouse firmware and an iPad companion app. **The current firmware is not a standalone Bluetooth mouse, and the Mac app does not run on iPadOS.**

This is an experimental accessibility project. Fit, comfortable movement ranges and sound detection need testing for each person and mounting position.

## How it works

```text
Head movement / mouth sound
          ↓
XIAO Sense IMU / microphone
          ↓ USB or encrypted Bluetooth sensor data
Desktop app: calibration → filtering → gestures / click detection
          ↓
System pointer, mouse buttons and scrolling
```

Keep the desktop app running for motion and click processing. USB and Bluetooth use the same processing engine. The Bluetooth firmware currently supports one connected host at a time.

## Hardware

| Component | Purpose |
| --- | --- |
| Seeed Studio XIAO nRF52840 Sense | nRF52840 processor, six-axis IMU, microphone and Bluetooth |
| USB-C data cable | Initial firmware upload, USB operation and power |
| Secure glasses/ear mount | Keeps the sensor orientation fixed relative to the head |
| Optional compatible battery | Untethered operation after charging and battery suitability are checked |

Use the **Sense** variant for the built-in IMU and microphone. See the [XIAO firmware guide](firmware/xiao_head_mouse/README.md) for board setup, upload instructions and the USB/Bluetooth protocol.

The [original Arduino Nano + MPU-6050 sketch](firmware/head_mouse/head_mouse.ino) is also retained. The maintained wearable setup uses the XIAO Sense.

## Use the Mac app

A packaged app can be built using the instructions below. Generated `.app`, `.dmg` and `.zip` installers are excluded from Git; copying or cloning this repository does not include a prebuilt installer.

1. Upload the [XIAO firmware](firmware/xiao_head_mouse/README.md) to the board.
2. Install **Head Mouse.app** in Applications and open it. Click its pointer icon in the menu bar.
3. In **Settings**, select USB or Bluetooth, find/select the XIAO and connect. Approve Bluetooth access or pairing if requested.
4. Allow **Head Mouse** under **System Settings → Privacy & Security → Accessibility** for computer pointer control.
5. Wear the device in its intended position and select **Calibrate…** in Controls.
6. Follow the centred prompts: look forward, hold still, turn right by about **5–10°**, return to centre and nod down. Each valid capture advances automatically.
7. After **Calibrated.**, select **Turn on computer control**, or Done to return to the menu.

Computer control starts **off**. Dwell clicking and mode gestures default **on**. The menu opens in Settings when disconnected. A connected device needing calibration shows an orange Calibrate button; a usable calibration returns it to the normal colour.

### Calibration and stopping

Calibration has a transparent background, bold instructions, countdowns and live progress bars. Stillness validation looks for a continuous steady two-second window and can extend while the device settles. Invalid movement offers a retry. Cancel or **Esc** keeps the previous calibration; settings are replaced only when the whole sequence succeeds.

- **Turn off computer control** stops pointer movement and clicks.
- **Disconnect** or **Quit Head Mouse** also stops control and releases a held drag.
- **Esc** pauses while the full setup window has keyboard focus; it is not a system-wide emergency shortcut.
- Closing the full setup window leaves the menu bar app running.
- Lost or stale motion readings pause control and release held buttons.

After reopening or reconnecting, use **Re-zero drift** if the mounting is unchanged. Run full calibration if the device has shifted. **Recenter head · 3 s** pauses movement while you return to a comfortable position, preserving the actual pointer location.

## Controls

| Setting | Behaviour |
| --- | --- |
| Mode 1 | Click → Drag → Scroll |
| Mode 2 | Click → Double click → Right click |
| Dwell | Hold the pointer still to perform the selected action; default 1 second, adjustable from 0.5–3 seconds |
| Sound | A tongue click or mouth pop performs the selected action; use Sound setup / test first |
| Pointer speed | Base movement gain |
| Ignore tiny movements | Suppresses small unintended movements |
| Computer sensitivity | Live multiplier for computer pointer movement; also scales scrolling |
| Scroll | Tilt/nod down to scroll down, up for up; return to neutral to stop |

Drag mode uses one activation to pick up and another to release. Scroll mode suspends clicking and uses a roughly two-degree neutral zone. More tilt increases speed, up to a capped maximum.

Dwell requires movement to arm and movement after a completed click before another click can occur. The mode icon’s halo shows the dwell countdown. The icon uses distinct colours/markers for click, drag, scroll, double click and right click, and stays within screen edges.

### Default gestures

- **Two quick left–right pairs:** cycle actions within the selected mode set. Four alternating strokes; either direction can start.
- **Three up–down pairs, starting up:** recenter the head.

Gestures use small calibrated head movements and do not stop normal pointer movement while being recognised. Mode switching is suspended while a drag is held. **Edit gestures…** in full setup changes the mappings.

### Sound clicking and privacy

Sound detection uses short transient/envelope measurements, not a trained speech or tongue-click classifier. Speech, knocks or other sharp noises can trigger it; test in the intended environment before enabling computer control.

The XIAO microphone runs only when Sound mode or sound testing requests it. Firmware sends short summaries such as peak and RMS levels. **Raw audio is not transmitted, recorded or uploaded by the application.** The computer’s microphone is not used.

### Sip-and-puff click prototype

A passive sip-and-puff switch is a design option for an intentional click. The [Origin Instruments passive switch](https://www.orin.com/access/sip-puff/) provides separate normally open sip and puff contacts through 3.5 mm jacks. The headset kit positions the mouthpiece on a wearable boom. The gooseneck kit clamps to a desk and is a way to test reach and comfort before mounting anything on the glasses.

For a bench prototype, connect the passive puff contact between XIAO **D0** and **GND**, with D0 configured as `INPUT_PULLUP`. A momentary pushbutton can stand in for the pressure switch. The proposed firmware would send one debounced event per press and re-arm after release. A proposed **Switch** click method would trigger the current Head Mouse action, including click, double click, right click or drag pickup and release. Bench-test that holding the switch produces one event, and check in Practice that puffing does not move the pointer away from the target.

The XIAO firmware and Head Mouse app still need switch-event support for this wiring. The manufacturer's USB Breeze can act as a regular mouse button on Linux for a basic puff-to-click trial.

## Run on Linux

The same XIAO Sense firmware works with the Linux source launcher. The app opens a setup window on Linux and uses a virtual mouse for Wayland and X11. The setup window provides the calibration prompts, mode and dwell status. On Ubuntu GNOME 50, you can also install the pointer badge described below.

On Ubuntu or Debian, install Python and Tk, then create a virtual environment:

```sh
sudo apt install python3-tk python3-venv python3-dev build-essential linux-libc-dev
python3 -m venv .venv
.venv/bin/python -m pip install -r desktop/requirements.txt
```

Computer control requires read/write access to `/dev/uinput`. The following one-time setup loads the kernel module and grants access to the current user through a dedicated group. Membership grants the ability to generate virtual input events.

```sh
sudo groupadd -f headmouse
sudo usermod -aG headmouse "$(id -un)"
printf '%s\n' 'KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="headmouse", MODE="0660"' | sudo tee /etc/udev/rules.d/99-headmouse-uinput.rules
printf '%s\n' uinput | sudo tee /etc/modules-load.d/headmouse.conf
sudo modprobe uinput
sudo udevadm control --reload-rules
sudo udevadm trigger --action=add --subsystem-match=misc --sysname-match=uinput
```

For USB on Ubuntu or Debian, add yourself to the serial device group with `sudo usermod -aG dialout "$(id -un)"`. For Bluetooth, install BlueZ if needed (`sudo apt install bluez`), turn on Bluetooth in desktop settings, and approve pairing if prompted. Log out and back in after changing group membership.

```sh
.venv/bin/python desktop/head_mouse.py --diagnose
.venv/bin/python desktop/head_mouse.py
```

Select USB or Bluetooth, click **Find device**, select the XIAO and connect. USB devices typically appear as `/dev/ttyACM0`. Select **Guided calibration…** and copy the animated head as it holds still, turns right and nods down. Wait for the countdown before each movement and hold the final pose until the progress bar fills. The three manual calibration buttons are also available. Use **Start practice** to verify directions, then pause practice and turn on **Computer control**. Turn it off in the window, press Esc while the window has focus, disconnect, or close the window to stop. Linux dwell uses movement from the head sensor, so an external mouse or touchpad does not reset its timer.

### Top-bar menu and pointer badge on Ubuntu GNOME 50

The optional GNOME Shell extension adds a mouse icon to the top bar. Use it to change the action, control set or click method, pause or enable pointer control, recenter, calibrate, disconnect or reopen the full setup window. Closing the setup window hides it while the top-bar menu is available. Use **Quit Head Mouse** in the menu to exit.

The extension also shows the current action beside the pointer. The ring fills as a dwell click approaches, and the badge shows when a drag is held or when recentering. It disappears when computer control is paused and lets clicks pass through. Both features work with XIAO and AirPods.

From the repository folder, install the extension and the application launcher:

```sh
.venv/bin/python desktop/install_gnome_extension.py
```

If you use a custom startup script, pass it with `--launcher /absolute/path/to/launcher`. Sign out of Ubuntu and back in after installing or updating the extension. For a first installation, enable it:

```sh
gnome-extensions enable head-mouse-badge@carneym.github
```

Use the top-bar mouse icon to open Head Mouse. Leave **Mode icon + timer** checked if you want the badge beside the pointer during computer control.

### AirPods Pro on Linux (experimental)

1. Pair the earbuds in Ubuntu Bluetooth settings. Put both earbuds in and connect them if Ubuntu has not connected already.
2. In Head Mouse, choose **AirPods Pro**, click **Find device**, select the pair, and click **Connect AirPods Pro**.
3. When motion readings appear, open **Guided calibration…** and follow the animated head. Start practice and check both directions before enabling computer control.

AirPods use the existing movement, dwell click, drag, scroll, and gesture controls. XIAO mouth-sound clicking uses the XIAO firmware's microphone stream. AirPods use dwell clicking. Calibrate again after each connection. Head Mouse stops control if readings go stale or it detects a change in the primary earbud or wearing state. The saved XIAO calibration is kept separately from the AirPods session.

This Linux backend targets the SensorDataWX protocol documented on AirPods Pro 2. Other AirPods Pro models and firmware may behave differently, and the Head Mouse integration still needs hardware verification. If Ubuntu sees the earbuds but the app gets no motion, wear both earbuds, reconnect them in Ubuntu, and close other apps that use the AirPods accessory connection. The on-wire format and motion units are described in [MousePods](https://github.com/starman-tech/Mousepods/blob/main/docs/DISCOVERIES.md) and [Auricle](https://github.com/AlexAli29/auricle/blob/main/docs/PROTOCOL.md).

## Run from source on macOS

The tested development environment is **arm64 Python 3.14 with Tk on macOS**. Install Python/Tk first and verify Tk with `python3.14 -m tkinter`.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r desktop/requirements.txt
.venv/bin/python desktop/build_macos_app.py
open "Head Mouse.app"
```

The development launcher declares Bluetooth usage and uses this checkout and virtual environment in place. Rebuild it after moving the project. It is different from the self-contained release app.

For USB-only development:

```sh
.venv/bin/python desktop/head_mouse.py
```

A plain Python launch can have a different macOS permission identity; use the native launcher for normal Bluetooth testing. Choose the current serial port in Settings rather than relying on a port name from another Mac.

### Build the standalone app and installers

On an Apple silicon Mac:

```sh
.venv/bin/python -m pip install -r packaging/requirements-build.txt
.venv/bin/python packaging/build_release.py
```

Outputs are placed in `release/`: an Apple silicon DMG, ZIP installer, installation instructions and verification metadata. The app bundles Python, its native dependencies, icons and a separate menu helper; recipients do not need Homebrew or Python. See [build details](packaging/BUILD.txt) and [installation instructions](packaging/INSTALL.txt).

The build checks architecture, minimum macOS version, code signatures and external library dependencies. Installers include dependency notices and matching build sources, and exclude saved profiles. The current personal/testing package is **ad-hoc signed, not Apple notarized**. Developer ID signing is available through `--identity`; public distribution also needs Apple's notarization/stapling process.

Installed app settings are stored at:

```text
~/Library/Application Support/Head Mouse/profile.json
```

Development runs use `desktop/.head_mouse_profile.json`. Both contain user/device-specific settings; neither is committed. Each new Mac needs its own device setup, permission approval and calibration.

## Simulator and optional practice game

The simulator works without hardware:

```sh
python3 simulator/server.py
```

Open **http://127.0.0.1:8765**. It generates virtual IMU samples and uses the desktop motion engine. See the [simulator guide](simulator/README.md) for controls and modelling limits.

The separate **Neon Drift** arcade experiment lets you practise pointer movement:

```sh
python3 arcade_practice/server.py --open
```

It runs locally on port 8766 and does not configure the device or calibration. See [arcade practice](arcade_practice/README.md). The entire `arcade_practice/` folder can be removed without affecting the head mouse.

## Enclosure prototype

The [enclosure folder](enclosure/README.md) contains an editable CAD generator, STL files and a strap-fit test for attaching the XIAO/battery enclosure to glasses. Check component dimensions and glasses-arm fit before printing the full enclosure. These are prototype files, not a validated fit for every frame or battery.

## Tests and diagnostics

```sh
.venv/bin/python -m unittest discover -s desktop -p 'test_*.py'
.venv/bin/python -m unittest discover -s simulator -p 'test_*.py'
node --test arcade_practice/test_flight.mjs
```

The desktop suite covers calibration, stale-stream handling, pointer event payloads, dwell, sound, gestures, scrolling, menu commands and portable preferences. Tests mock computer input rather than moving the real pointer.

For a packaged build, these checks do not connect to the device or generate pointer events:

```sh
"/Applications/Head Mouse.app/Contents/MacOS/Head Mouse" --diagnose
"/Applications/Head Mouse.app/Contents/MacOS/Head Mouse" --self-check
```

Tests and component checks do not replace real-device testing of comfort, direction, latency, drift or sound false positives.

## Repository layout

| Folder | Contents |
| --- | --- |
| `desktop/` | macOS and Linux apps, motion/click processing, menu helper, calibration overlay and tests |
| `firmware/xiao_head_mouse/` | Current XIAO Sense USB/Bluetooth firmware |
| `firmware/head_mouse/` | Original Nano/MPU-6050 prototype |
| `packaging/` | Standalone app/installer build, verification, icons and dependency notices/sources |
| `simulator/` | Hardware-free calibration and movement simulator |
| `arcade_practice/` | Optional, removable pointer-practice game |
| `enclosure/` | CAD generator, previews and prototype print files |

## iPad roadmap

An iPad version is planned, including support for an iPad Pro 13-inch M4. It needs updated XIAO firmware that performs motion processing and sends Bluetooth HID mouse commands directly, plus an optional native iPad companion app for pairing, guided calibration and settings. iPadOS would provide its system pointer and AssistiveTouch dwell behaviour. **This functionality is not implemented in this repository yet.**

## Licenses

Third-party software and artwork retain their original licenses. Lucide artwork includes its license in `desktop/assets/lucide/`; packaging includes runtime notices and the matching pynput LGPL source archive. No project-wide open-source license has been selected for the original application code.
