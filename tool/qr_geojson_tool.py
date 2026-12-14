"""
QR GeoJSON Tool
---------------
Mengenkripsi file GeoJSON dengan passcode (AES-256-GCM, kunci dari PBKDF2-SHA256),
menyimpannya sebagai data/<ID>.enc untuk diunggah ke GitHub Pages, lalu membuat
PDF QR code yang mengarah ke halaman pembuka: <BASE_URL>?id=<ID>

Pakai GUI : python qr_geojson_tool.py
Pakai CLI : python qr_geojson_tool.py file.geojson --passcode RAHASIA --base-url https://namamu.github.io/geo/ --out output

Butuh: pip install cryptography "qrcode[pil]" reportlab
"""
import argparse, base64, json, os, secrets, sys, uuid
from datetime import datetime

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITERATIONS = 310_000
DISCLAIMER = "Information in the QR-Code is subjected for export-import purposes only"
CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".qr_geojson_tool.json")


# ---------- enkripsi ----------
def encrypt_payload(payload: dict, passcode: str) -> dict:
    salt = secrets.token_bytes(16)
    iv = secrets.token_bytes(12)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITERATIONS).derive(passcode.encode("utf-8"))
    ct = AESGCM(key).encrypt(iv, json.dumps(payload, ensure_ascii=False).encode("utf-8"), None)
    b = lambda x: base64.b64encode(x).decode("ascii")
    return {"v": 1, "alg": "AES-256-GCM", "kdf": "PBKDF2-SHA256", "iter": ITERATIONS, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


def decrypt_envelope(env: dict, passcode: str) -> dict:
    d = lambda x: base64.b64decode(x)
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=d(env["salt"]), iterations=env["iter"]).derive(passcode.encode("utf-8"))
    return json.loads(AESGCM(key).decrypt(d(env["iv"]), d(env["ct"]), None))


def load_geojson(path: str) -> dict:
    with open(path, "r", encoding="utf-8-sig") as f:
        gj = json.load(f)
    if not isinstance(gj, dict) or gj.get("type") not in (
        "FeatureCollection", "Feature", "Point", "MultiPoint", "LineString",
        "MultiLineString", "Polygon", "MultiPolygon", "GeometryCollection"):
        raise ValueError("File ini bukan GeoJSON yang valid (field 'type' tidak dikenali).")
    return gj


# ---------- PDF QR ----------
def make_qr_pdf(url: str, doc_id: str, pdf_path: str):
    import qrcode
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=2)
    qr.add_data(url); qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

    w, h = A4
    c = canvas.Canvas(pdf_path, pagesize=A4)
    c.setTitle(doc_id)
    size = 6 * 28.35  # 6 cm
    x, y = (w - size) / 2, h / 2 - size / 2 + 40
    c.drawImage(ImageReader(img), x, y, size, size)
    c.setFont("Helvetica", 11); c.drawCentredString(w / 2, y - 22, doc_id)
    c.setFont("Helvetica-Bold", 9); c.drawCentredString(w / 2, y - 44, "Disclaimer")
    c.setFont("Helvetica", 8.5); c.drawCentredString(w / 2, y - 57, DISCLAIMER)
    c.showPage(); c.save()


# ---------- proses utama ----------
def generate(geojson_path: str, passcode: str, base_url: str, out_dir: str) -> dict:
    if len(passcode) < 8:
        raise ValueError("Passcode minimal 8 karakter.")
    if not base_url.lower().startswith("https://"):
        raise ValueError("Base URL harus diawali https://")
    gj = load_geojson(geojson_path)
    doc_id = str(uuid.uuid4())
    payload = {"filename": os.path.basename(geojson_path), "created": datetime.now().strftime("%Y-%m-%d %H:%M"), "geojson": gj}
    env = encrypt_payload(payload, passcode)

    data_dir = os.path.join(out_dir, "data"); os.makedirs(data_dir, exist_ok=True)
    enc_path = os.path.join(data_dir, doc_id + ".enc")
    with open(enc_path, "w", encoding="utf-8") as f:
        json.dump(env, f)

    # cek ulang: file .enc harus bisa dibuka lagi dengan passcode yang sama
    with open(enc_path, encoding="utf-8") as f:
        assert decrypt_envelope(json.load(f), passcode)["geojson"] == gj

    url = base_url.rstrip("/") + "/?id=" + doc_id
    pdf_path = os.path.join(out_dir, doc_id + ".pdf")
    make_qr_pdf(url, doc_id, pdf_path)
    return {"id": doc_id, "url": url, "enc": enc_path, "pdf": pdf_path}


# ---------- GUI ----------
def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox

    cfg = {}
    if os.path.exists(CONFIG_FILE):
        try: cfg = json.load(open(CONFIG_FILE, encoding="utf-8"))
        except Exception: cfg = {}

    root = tk.Tk(); root.title("QR GeoJSON Tool"); root.resizable(False, False)
    pad = {"padx": 10, "pady": 5}
    v_file, v_pass, v_pass2 = tk.StringVar(), tk.StringVar(), tk.StringVar()
    v_url = tk.StringVar(value=cfg.get("base_url", "https://namamu.github.io/geo/"))
    v_out = tk.StringVar(value=cfg.get("out_dir", os.path.join(os.path.expanduser("~"), "QR_GeoJSON_Output")))

    def row(r, label, var, show=None, browse=None):
        tk.Label(root, text=label, anchor="w").grid(row=r, column=0, sticky="w", **pad)
        tk.Entry(root, textvariable=var, width=52, show=show).grid(row=r, column=1, **pad)
        if browse: tk.Button(root, text="Pilih...", command=browse).grid(row=r, column=2, **pad)

    row(0, "File GeoJSON", v_file, browse=lambda: v_file.set(filedialog.askopenfilename(filetypes=[("GeoJSON", "*.geojson *.json")]) or v_file.get()))
    row(1, "Passcode", v_pass, show="•")
    row(2, "Ulangi passcode", v_pass2, show="•")
    row(3, "Base URL halaman", v_url)
    row(4, "Folder output", v_out, browse=lambda: v_out.set(filedialog.askdirectory() or v_out.get()))

    def do_generate():
        if not v_file.get():
            messagebox.showerror("Belum lengkap", "Pilih file GeoJSON dulu."); return
        if v_pass.get() != v_pass2.get():
            messagebox.showerror("Passcode", "Passcode dan ulangan passcode tidak sama."); return
        try:
            r = generate(v_file.get(), v_pass.get(), v_url.get().strip(), v_out.get())
        except Exception as e:
            messagebox.showerror("Gagal", str(e)); return
        json.dump({"base_url": v_url.get().strip(), "out_dir": v_out.get()}, open(CONFIG_FILE, "w", encoding="utf-8"))
        messagebox.showinfo("Selesai",
            f"ID: {r['id']}\n\nUnggah file ini ke folder data/ di repo GitHub:\n{r['enc']}\n\n"
            f"PDF QR:\n{r['pdf']}\n\nLink QR:\n{r['url']}\n\nKirim passcode ke penerima secara terpisah.")
        v_pass.set(""); v_pass2.set("")

    tk.Button(root, text="Buat QR + File Terenkripsi", command=do_generate, bg="#1f5a3d", fg="white",
              font=("Segoe UI", 10, "bold"), padx=12, pady=6).grid(row=5, column=1, pady=12)
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run_gui()
    else:
        ap = argparse.ArgumentParser(description="Enkripsi GeoJSON + buat PDF QR code")
        ap.add_argument("geojson"); ap.add_argument("--passcode", required=True)
        ap.add_argument("--base-url", required=True); ap.add_argument("--out", default="output")
        a = ap.parse_args()
        r = generate(a.geojson, a.passcode, a.base_url, a.out)
        print(json.dumps(r, indent=2, ensure_ascii=False))
