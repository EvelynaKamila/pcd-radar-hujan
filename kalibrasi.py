import glob
import json
import os
import sys

import cv2
import matplotlib.pyplot as plt
import numpy as np

import config as C

if os.path.exists(C.CAL_FILE):
    os.remove(C.CAL_FILE)      # buang kalibrasi lama supaya tidak terpakai kalau kali ini gagal

files = sorted(glob.glob(os.path.join(C.INPUT_DIR, "*.png")))
if not files:
    sys.exit(f"Tidak ada PNG di '{C.INPUT_DIR}'. Cek INPUT_DIR di config.py")
print(f"Ditemukan {len(files)} PNG. Gambar kalibrasi: {os.path.basename(files[0])}")

img = cv2.cvtColor(cv2.imread(files[0]), cv2.COLOR_BGR2RGB)
print("Ukuran gambar:", img.shape[1], "x", img.shape[0])

fig, ax = plt.subplots(figsize=(9, 9))
ax.imshow(img)

langkah = ["KIRI", "KANAN", "ATAS", "BAWAH"]
pts = []
for i, nama in enumerate(langkah):
    ax.set_title(f"Klik {i + 1}/4: titik paling {nama} dari lingkaran {C.RING_KM} km\n"
                 "(pastikan ikon zoom/pan di toolbar tidak aktif)")
    fig.canvas.draw_idle()
    p = plt.ginput(1, timeout=0)
    if not p:
        sys.exit("Dibatalkan.")
    x, y = p[0]
    pts.append((x, y))
    ax.plot(x, y, "r+", ms=14)
    fig.canvas.draw_idle()
    print(f"Titik {i + 1} ({nama}): x={x:.1f}, y={y:.1f}")
plt.close(fig)

(xl, yl), (xr, yr), (xt, yt), (xb, yb) = pts

# ---- validasi ----
if xr - xl < 100 or yb - yt < 100:
    sys.exit("Titik-titik terlalu berdekatan / urutan salah. Urutan harus: KIRI, KANAN, ATAS, BAWAH. "
             "Jalankan ulang dan klik di tepi lingkaran terluar.")
if abs((xt + xb) / 2 - (xl + xr) / 2) > 25 or abs((yl + yr) / 2 - (yt + yb) / 2) > 25:
    sys.exit("Titik KIRI/KANAN dan ATAS/BAWAH tidak berpusat di tempat yang sama. "
             "Klik lebih teliti di tepi lingkaran yang sama, lalu jalankan ulang.")

cal = {
    "cx": (xl + xr) / 2,
    "cy": (yt + yb) / 2,
    "kmx": 2 * C.RING_KM / (xr - xl),
    "kmy": 2 * C.RING_KM / (yb - yt),
    "lebar": img.shape[1],
    "tinggi": img.shape[0],
}
with open(C.CAL_FILE, "w") as f:
    json.dump(cal, f, indent=2)
print("Tersimpan:", C.CAL_FILE)
print(f"Skala: {cal['kmx']:.3f} km/piksel (x), {cal['kmy']:.3f} km/piksel (y)")

# Gambar cek: lingkaran merah harus menimpa lingkaran hitam
t = np.linspace(0, 2 * np.pi, 400)
fig, ax = plt.subplots(figsize=(9, 9))
ax.imshow(img)
for r in (50, 100, 150, 200):
    ax.plot(cal["cx"] + r * np.cos(t) / cal["kmx"],
            cal["cy"] - r * np.sin(t) / cal["kmy"], "r--", lw=0.8)
ax.plot(cal["cx"], cal["cy"], "r+", ms=14)
ax.set_title("Cek: lingkaran merah harus menimpa lingkaran hitam")
plt.show()