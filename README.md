<div align="center">

# PC Remote

**Your PC, in your pocket.**
Control, stream, wake and move files to and from your Windows PC from your iPhone or Android phone.
Private, with no cloud account to sign up for. It runs on your own PC.

<img src="docs/demo.gif" width="260" alt="PC Remote demo"> &nbsp; <img src="docs/preview.png" width="560" alt="Home, Files and Control screens">

</div>

---

## What it does

| | |
|---|---|
| **Home** | Live CPU, RAM and GPU gauges, battery, one-tap lock, sleep and shut down |
| **Stream** | See and control your whole PC, or play games, through Moonlight |
| **Files** | Your own cloud storage: upload from your phone, download, preview, rename, delete (deleted items go to the Recycle Bin) |
| **Control** | Media keys, a clipboard that syncs between phone and PC, an app launcher, restart and shut down |
| **Wake** | Turn your PC on from your phone (Wake-on-LAN) |
| **Claude** | Approve Claude Code prompts from your phone and check your usage limit |
| **Android** | Installs like a real app. Share photos from the Gallery straight to your PC. |

Everyone installs PC Remote on **their own PC** and gets their own secret key, so nobody else can reach your PC.

---

## Setup (about 5 minutes)

### Step 1: Install it on your Windows PC

**Option A: one command (easiest)**

1. Press the **Windows key**, type **PowerShell** and open it.
2. Paste this line and press **Enter**:
   ```powershell
   irm https://raw.githubusercontent.com/tipsytechyipsy-boop/pc-remote/main/install.ps1 | iex
   ```

**Option B: download it**

1. Click the green **Code** button at the top of this page, then **Download ZIP**.
2. Right-click the ZIP and choose **Extract All**. Put the folder somewhere permanent, for example `Documents`.
3. Open the folder and double-click **`Setup.bat`**. If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**.

### Step 2: Follow the setup window
The setup does everything for you and asks a few yes/no questions. Press **Enter** to say yes.

| It will… | What you do |
|---|---|
| Install **Python** if you don't have it | Click **Yes** if Windows asks for permission |
| Install **Tailscale**, which lets you use the app from anywhere | Sign in with the Tailscale icon near the clock, using Google, Microsoft, Apple or GitHub |
| Turn on Tailscale **HTTPS**, a one-time step | A web page opens. Click **Enable** |
| Install **Sunshine**, for streaming (optional) | A page opens. Create a username and password |
| Start PC Remote and add it to Windows startup | Nothing |
| Show a **QR code** | Scan it with your phone in Step 3 |

### Step 3: Set up your phone
Keep your PC on, with `setup-qr.png` open on the screen. Then follow the guide for your phone.

<details open>
<summary><b>iPhone / iPad</b></summary>

1. **Install Tailscale.** Get **Tailscale** from the App Store. Sign in with the **same account** you used on the PC, tap **Connect**, and allow the VPN when asked. Leave it switched **on**.
2. **Open PC Remote.** Open the **Camera** app, point it at `setup-qr.png`, and tap the yellow link. If it opens in another browser, copy the link and paste it into **Safari**. Adding to the Home Screen only works from Safari.
3. **Add it to the Home Screen.** In Safari, tap the **Share** button (the square with an arrow pointing up). Scroll down, tap **Add to Home Screen**, make sure **Open as Web App** is on, then tap **Add**.
4. **Connect the app.** Open **PC Remote** from your Home Screen. The Home Screen app keeps its own storage, separate from Safari, so the first time it opens on the welcome screen. Tap **Scan QR code**, then **Allow** the camera, and point it at `setup-qr.png`. You'll see a green tick and the app connects.
5. **Done.** The status at the top should say **Online**. You won't need to scan again.

**Tips**
- If the scanner says the camera isn't available, make sure you opened the `https://….ts.net` address (Tailscale), not a `http://192.168…` one.
- If it shows **Offline**, check that the Tailscale VPN is on (there's a VPN icon in the status bar) and the PC is awake.
</details>

<details open>
<summary><b>Android</b></summary>

1. **Install Tailscale.** Get **Tailscale** from the Play Store. Sign in with the **same account** you used on the PC, tap **Connect**, and allow the VPN when asked. Leave it switched **on**.
2. **Open PC Remote.** Open your **Camera** app (or Google Lens) and point it at `setup-qr.png`, then tap the link. It opens in **Chrome**, already connected.
3. **Install the app.** Tap **Install app** in PC Remote (under Home > Connection settings, or on the welcome screen), or open Chrome's **menu (⋮)** and tap **Install app** (sometimes called **Add to Home screen**). Then tap **Install**.
4. **Open it from your app drawer or Home screen.** It opens full-screen with its own icon and splash screen. If it asks you to connect, tap **Scan QR code**, then **Allow** the camera, and scan `setup-qr.png`.
5. **Done.** The status at the top should say **Online**.

**Android extras**
- **Send files to your PC:** in Gallery, Files or any app, tap **Share**, then **PC Remote**. The files upload to your PC's **Phone Uploads** folder.
- **Shortcuts:** long-press the PC Remote icon to jump straight to **Files** or **Control**.

**Tips**
- If **Install app** doesn't appear, make sure you're in **Chrome** on the `https://….ts.net` address.
- If it shows **Offline**, check that Tailscale is connected (there's a key icon in the status bar) and the PC is awake.
</details>

### Step 4: Streaming (optional)
1. Install **Moonlight** on your phone.
2. Moonlight finds your PC. If it doesn't, tap **+** and type your PC's Tailscale IP (it starts with `100.`).
3. Moonlight shows a PIN. On the PC, open `https://localhost:47990`, go to **PIN**, and type it.
4. In PC Remote, tap **Stream your PC**, then open Moonlight and choose **Desktop**.

That's it.

---

## Turning the PC on from your phone
Wake-on-LAN works best when the PC is **asleep** (use **Sleep**, not Shut down) and connected by **Ethernet cable**.
1. In **Device Manager**, open your **Ethernet adapter** (often Realtek):
   - **Power Management** tab: tick "Allow this device to wake the computer" and "Only allow a magic packet".
   - **Advanced** tab: set **Wake on Magic Packet** to **Enabled**.
2. Go to **Control Panel > Power Options > Choose what the power buttons do** and untick **Turn on fast startup**.
3. Send the wake signal:
   - **On home Wi-Fi:** use any Wake-on-LAN app with your PC's MAC address. Run `ipconfig /all` and find the Ethernet adapter's "Physical Address".
   - **From an ESP32:** flash `esp32_wake/esp32_wake.ino` and add its address in PC Remote > Home > Connection settings.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| App says **Offline** | Is the PC on? Is Tailscale **on** on your phone? |
| **"Serve is not enabled on your tailnet"** | Open the link it shows, click **Enable**, then run `Setup.bat` again |
| Phone can't connect on home Wi-Fi | Run `Setup.bat` again and click **Yes** when Windows asks about the firewall |
| Lost the QR code | Run `Setup.bat` again. It makes a new one (your key stays the same). |
| Think someone has your QR code | Delete `config.json` and run `Setup.bat` again to get a new key |
| No **Add to Home Screen** on iPhone | You must use **Safari**, not Chrome |
| Home Screen app asks to connect again | iPhone keeps Home Screen apps separate from Safari. Tap **Scan QR code** in the app and scan `setup-qr.png` once. |
| Scanner says camera isn't available | The camera only works on the `https://…ts.net` address. Use Tailscale, or paste the token instead. |
| Old design still showing | Close the app fully and open it again |
| **Update** to the newest version | Run the Option A command again, or download it again and run `Setup.bat`. Your settings are kept. |

---

## Settings
Edit `config.json` in the PC Remote folder, then run `Setup.bat` again.

| Setting | What it does |
|---|---|
| `storage` | The folders your phone can see, as `"Name": "path"`. For example, add `"D drive": "D:\\"`. |
| `default_upload_folder` | Where uploads and shared files go first |
| `apps` | Apps the phone can open, as `"Name": "program or path"` |
| `claude.project_folder` | The folder that Claude Code remote opens in |
| `max_upload_gb` | Largest upload allowed |

## Safety
- Every action needs your secret key. Your key, `config.json`, `setup-qr.png` and `SETUP-LINK.txt` are **never uploaded**, so keep them private.
- The phone can only see the folders in `storage` and open the apps in `apps`. It can't run arbitrary commands.
- Restart and shut down wait 30 seconds, so you can tap **Cancel**.
- Don't open port 8765 on your router. Use Tailscale.

## Uninstall
Double-click **`Uninstall.bat`**, then delete the folder.

---
<sub>Made by Benniton · Built with Python (Flask) and a home-screen web app · Icons: Lucide (MIT)</sub>
