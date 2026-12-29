# uDraw Studio: Instant Artist (PS3) — Local Export Server

A one-click local server with a simple GUI that restores the **Export / Share Painting** online feature (and unlocks the online export trophy) in **uDraw Studio: Instant Artist** on **PlayStation 3**.

* **Works on stock Official Firmware (OFW)** — no CFW, no HEN, no game patches, and no console certificate installation required.
* **Saves your paintings locally** — every exported artwork is automatically extracted and saved as a `.png` in the `exports/` folder.
* **Zero manual config** — auto-detects your PC's IP, auto-generates the PS3-compatible TLS certificate chain, and auto-configures Windows Firewall rules.

---

## Requirements

* Windows 10 or 11 PC on the same network as your PS3
* [Python 3.10+](https://www.python.org/downloads/) (check **"Add Python to PATH"** during installation)
* *uDraw Studio: Instant Artist* on PS3 (BLUS / BLES)

---

## Quick Start (3 Steps)

### 1. Run the Server on Your PC
Double-click **`START.bat`** and click **Yes** on the Administrator prompt.
* On first launch, it automatically installs `cryptography`, adds Windows Firewall rules for ports `53` and `443`, generates the TLS certificate chain, and starts the GUI server.
* Note the **Your PC IP** shown at the top of the window (e.g., `192.168.1.50`).

### 2. Set Your PS3's Primary DNS
On your PS3:
1. Go to **Settings → Network Settings → Internet Connection Settings → Custom**.
2. Choose your connection type (Wired or Wireless).
3. Leave **IP Address Setting** on **Automatic** (and DHCP / MTU / Proxy / UPnP on their defaults).
4. Set **DNS Setting** to **Manual**:
   * **Primary DNS:** Your PC's IP address (shown in the app)
   * **Secondary DNS:** `1.1.1.1`
5. Save settings and test the connection. (PSN and all other PS3 services continue working normally.)

### 3. Export a Painting In-Game
1. Launch **uDraw Studio: Instant Artist**.
2. Open the gallery or finish a drawing and select **Export / Upload**.
3. The server will receive the PNG, save it to `exports/`, return a valid 7-character code (`{"status":1,"code":"XXXXXXX"}`), and the game will complete the upload and unlock the trophy!

---

## How It Works

```text
PS3 (Stock OFW) ──► Your Windows PC
                     ├─ UDP :53   DNS redirects ps3-udraw2-export.thqonline.com -> PC IP
                     │            (all other domains forwarded to 1.1.1.1 / 8.8.8.8)
                     └─ TCP :443  HTTPS (TLS 1.0) handles POST /udraw_upload.php/udraw_upload.php
                                  Saves PNG to exports/ & returns {"status":1,"code":"..."}
```

* **TLS on Stock OFW:** *uDraw Studio* uses Sony's `cellHttp`/`cellSsl` stack against `https://ps3-udraw2-export.thqonline.com/udraw_upload.php/udraw_upload.php`. On startup, `cert_gen.py` pulls a PS3-trusted root CA from the local Windows certificate store and generates an intermediate certificate with an unknown signature OID (`1.3.6.1.4.1.55555.123`), allowing `cellSsl` to accept the locally signed leaf certificate without modifying the console.
* **Response Format:** Reverse-engineering `TP2Uploader` in `EBOOT.ELF` shows the game expects a 2-field JSON response where the first field evaluates to `1` (`status: 1`) and the second field is a 7-character image code.

---

## Troubleshooting

* **"Port Already In Use" error:** Another service on your PC (such as IIS, Apache, XAMPP, a VPN, or Windows DNS Client/ICS) is using UDP 53 or TCP 443. Close it and click **Start Server** again.
* **PS3 says servers are unavailable and nothing appears in the log:**
  * Double-check that your PS3's **Primary DNS** matches the IP selected in the app.
  * If your PC has multiple network adapters (VPN, VirtualBox, Wi-Fi + Ethernet), pick the right LAN IP from the dropdown and restart the server.
  * Make sure your router does not have "DNS Rebind Protection" or forced DNS interception enabled.

---

## Disclaimer

This is an independent fan preservation project and is not affiliated with or endorsed by Sony, THQ, or Pipeworks. No copyrighted game files are included. Licensed under the [MIT License](LICENSE).

Here is an updated **`README.md`** (plus a **Credits** section) you can copy-paste straight into your repository so the `cellSsl` unknown-signature-OID bypass is properly credited alongside the *uDraw Studio* reverse engineering:

```markdown
# uDraw Studio: Instant Artist (PS3) — Local Export Server

A one-click local server with a simple GUI that restores the **Export / Share Painting** online feature (and unlocks the online export trophy) in **uDraw Studio: Instant Artist** on **PlayStation 3**[cite: 2].

* **Works on stock Official Firmware (OFW)** — no CFW, no HEN, no game patches, and no console certificate installation required[cite: 2].
* **Saves your paintings locally** — every exported artwork is automatically extracted and saved as a `.png` in the `exports/` folder[cite: 2].
* **Zero manual config** — auto-detects your PC's IP, auto-generates the PS3-compatible TLS certificate chain, and auto-configures Windows Firewall rules[cite: 2].

---

## Requirements

* Windows 10 or 11 PC on the same network as your PS3[cite: 2]
* [Python 3.10+](https://www.python.org/downloads/) (check **"Add Python to PATH"** during installation)[cite: 2]
* *uDraw Studio: Instant Artist* on PS3 (BLUS / BLES)[cite: 2]

---

## Quick Start (3 Steps)

### 1. Run the Server on Your PC
Double-click **`START.bat`** and click **Yes** on the Administrator prompt[cite: 2].
* On first launch, it automatically installs `cryptography`, adds Windows Firewall rules for ports `53` and `443`, generates the TLS certificate chain, and starts the GUI server[cite: 2].
* Note the **Your PC IP** shown at the top of the window (e.g., `192.168.1.50`)[cite: 2].

### 2. Set Your PS3's Primary DNS
On your PS3:
1. Go to **Settings → Network Settings → Internet Connection Settings → Custom**[cite: 2].
2. Choose your connection type (Wired or Wireless)[cite: 2].
3. Leave **IP Address Setting** on **Automatic** (and DHCP / MTU / Proxy / UPnP on their defaults)[cite: 2].
4. Set **DNS Setting** to **Manual**:
   * **Primary DNS:** Your PC's IP address (shown in the app)
   * **Secondary DNS:** `1.1.1.1`[cite: 2]
5. Save settings and test the connection. (PSN and all other PS3 services continue working normally.)[cite: 2]

### 3. Export a Painting In-Game
1. Launch **uDraw Studio: Instant Artist**[cite: 2].
2. Open the gallery or finish a drawing and select **Export / Upload**[cite: 2].
3. The server will receive the PNG, save it to `exports/`, return a valid 7-character code (`{"status":1,"code":"XXXXXXX"}`), and the game will complete the upload and unlock the trophy![cite: 2]

---

## How It Works

```text
PS3 (Stock OFW) ──► Your Windows PC
                     ├─ UDP :53   DNS redirects ps3-udraw2-export.thqonline.com -> PC IP
                     │            (all other domains forwarded to 1.1.1.1 / 8.8.8.8)
                     └─ TCP :443  HTTPS (TLS 1.0) handles POST /udraw_upload.php/udraw_upload.php
                                  Saves PNG to exports/ & returns {"status":1,"code":"..."}

```

* **TLS on Stock OFW:** *uDraw Studio* uses Sony's `cellHttp`/`cellSsl` stack against `https://ps3-udraw2-export.thqonline.com/udraw_upload.php/udraw_upload.php`. On startup, `cert_gen.py` pulls a PS3-trusted root CA from the local Windows certificate store and generates an intermediate certificate with an unknown signature OID (`1.3.6.1.4.1.55555.123`), allowing `cellSsl` to accept the locally signed leaf certificate without modifying the console.


* **Response Format:** Reverse-engineering `TP2Uploader` in `EBOOT.ELF` shows the game expects a 2-field JSON response where the first field evaluates to `1` (`status: 1`) and the second field is a 7-character image code.



---

## Troubleshooting

* **"Port Already In Use" error:** Another service on your PC (such as IIS, Apache, XAMPP, a VPN, or Windows DNS Client/ICS) is using UDP 53 or TCP 443. Close it and click **Start Server** again.


* **PS3 says servers are unavailable and nothing appears in the log:**
* Double-check that your PS3's **Primary DNS** matches the IP selected in the app.


* If your PC has multiple network adapters (VPN, VirtualBox, Wi-Fi + Ethernet), pick the right LAN IP from the dropdown and restart the server.


* Make sure your router does not have "DNS Rebind Protection" or forced DNS interception enabled.





---

## Credits & Acknowledgments

* **PS3 `cellSsl` Unknown Signature OID Bypass:** Discovered and documented by **[AUTHOR / HANDLE HERE]** for the *Darksiders II* PS3 server revival (`thq-connect` / `cellSsl` chain validation bypass), adapted here to anchor against a PS3 system root CA in `CA_LIST.cer`.
* **uDraw Studio Protocol & `TP2Uploader` Reverse Engineering:** Response format (`{"status":1,"code":"XXXXXXX"}`), GUI, and standalone DNS/HTTPS server implementation for *uDraw Studio: Instant Artist*.

---

## Disclaimer

This is an independent fan preservation project and is not affiliated with or endorsed by Sony, THQ, or Pipeworks. No copyrighted game files are included. Licensed under the [MIT License](https://www.google.com/search?q=LICENSE).
## Credits & Acknowledgments

* **PS3 `cellSsl` Unknown Signature OID Bypass:** Discovered and documented by **[[frrstgvmp](https://github.com/frrstgvmp/darksiders2-ps3-mail-server)]** for the *Darksiders II* PS3 server revival (`thq-connect` / `cellSsl` chain validation bypass), adapted here to anchor against a PS3 system root CA in `CA_LIST.cer`.
* **uDraw Studio Protocol & `TP2Uploader` Reverse Engineering:** Response format (`{"status":1,"code":"XXXXXXX"}`), GUI, and standalone DNS/HTTPS server implementation for *uDraw Studio: Instant Artist*.
* **AI Assistance Disclosure:** Portions of the PowerPC disassembly analysis, Python server/GUI code, batch launcher, and documentation in this repository were developed and debugged with AI assistance (Google Gemini) and verified on real PlayStation 3 hardware.

---

## Disclaimer

This is an independent fan preservation project and is not affiliated with or endorsed by Sony, THQ, or Pipeworks. No copyrighted game files are included. Licensed under the [MIT License](LICENSE). Not approved by PSNProfiles.com.


