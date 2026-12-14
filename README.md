# QR GeoJSON — Setup Guide (GitHub Pages + encrypted GeoJSON)

One page does two jobs automatically:

- **Open the bare URL** (`.../geo/`) → **Generator**: upload a GeoJSON, set a passcode, get the QR + encrypted file. Everything runs in your browser.
- **Open a QR link** (`.../geo/?id=<ID>`) → **Viewer**: the recipient enters the passcode, sees the map, and downloads the GeoJSON.

Files stored in the repo are encrypted with AES-256-GCM (key from PBKDF2-SHA256, 310,000 iterations). Without the passcode the content cannot be read. The passcode is never uploaded anywhere.

---

## 1. Publish the page once

1. Create a GitHub account and a new repository, e.g. `geo` (public is fine).
2. Upload the contents of the `site/` folder: `index.html` (viewer — this is what the QR opens), `generate.html` (your private generator), and the `data/` folder.
3. Open **Settings → Pages → Build and deployment**, choose **Deploy from a branch**, branch `main`, folder `/ (root)`, then **Save**.
4. Wait 1–2 minutes. Your page is live at `https://<account>.github.io/geo/`.

The `data/` folder holds a demo file. Test the viewer at `https://<account>.github.io/geo/?id=contoh-demo-0001` with passcode `demo-geojson-2026`, then delete that demo file.

## 2. Create a QR for a GeoJSON (in the browser)

1. Open `https://<account>.github.io/geo/generate.html`. This is your private generator (don't share this link with clients). It handles one file or a whole batch.
2. Choose the GeoJSON file, set a passcode (min. 8 characters), and confirm the page link is your GitHub Pages URL.
3. Click **Generate QR & encrypted file**. You get:
   - **Download encrypted file (.enc)** → upload this to the `data/` folder of your repo.
   - **QR as PDF / PNG** → the QR to put on your document.
   - The exact link the QR points to.
4. Send the passcode to the recipient **separately** from the QR (email or chat), never printed next to the QR.

That's the whole flow — no Python needed. The `.enc` filename already matches the ID in the QR, so just drag it into the repo's `data/` folder (**Add file → Upload files**).

Clients only ever get the QR. Scanning it opens `index.html` (the viewer); they never see the generator. If someone opens the bare `index.html` without a QR, they just get a "Scan a QR code" message — no generator, no data.

## Batch mode (many files, one passcode)

In the generator, select several GeoJSON files at once and set a single passcode. After generating you get:

- **Download all .enc (ZIP)** — unzip it, then upload all the `.enc` files into the `data/` folder.
- **All QR (PDF)** — one page per file, ready to print and attach.
- **ID list (CSV)** — a record of filename → ID → link for your own tracking.

Invalid files are skipped and listed, the rest still go through. Each file still gets its own unique ID and QR; only the passcode is shared.

## 3. Optional: command-line / .exe generator

The folder `tool/qr_geojson_tool.py` does the same thing offline (GUI or CLI) and produces the identical encrypted format, if you prefer a desktop app.

```
pip install cryptography "qrcode[pil]" reportlab
python tool/qr_geojson_tool.py                     # GUI
# or
python tool/qr_geojson_tool.py plot.geojson --passcode "PassKuat2026!" --base-url https://<account>.github.io/geo/ --out output
```

Build an .exe: `pip install pyinstaller` then `pyinstaller --onefile --windowed --name QR_GeoJSON_Tool tool/qr_geojson_tool.py`.

## Security notes

- **Passcode strength is the security.** Use 10–12+ mixed characters, and a different passcode per buyer or shipment.
- **No revocation / no access log.** If a passcode leaks, delete the `.enc` from the repo and re-generate with a new passcode and new QR; the old link stops working. If you need access logs or expiry, move to a server-based setup (Cloudflare Workers).
- **The original GeoJSON filename** is stored inside the encrypted data, so it is not visible in the repo.
- **Perban BIG 1/2026:** coordinates finer than 4 decimal places shared with parties abroad need approval from the Head of BIG. This page limits who can download, but it does not replace that approval.
- Map uses Leaflet (cdnjs) with Esri satellite + OpenStreetMap imagery. Decryption happens entirely in the browser.
