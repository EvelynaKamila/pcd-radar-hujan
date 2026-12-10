import csv
import glob
import json
import os
import re
import sys

import cv2
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from scipy.spatial import cKDTree

import config as C

try:
    import pyart  # noqa: F401  (mendaftarkan colormap NWSRef)
except ImportError:
    sys.exit("Install dulu: pip install arm_pyart")

os.makedirs(C.OUTPUT_DIR, exist_ok=True)

# Batas kelas: sedang, lebat, ekstrem (skala BMKG: 35 / 45 / 55 dBZ).
# Dua nilai pertama diambil dari KELAS_DBZ, batas ekstrem dari BATAS_EKSTREM.
BATAS_KELAS = list(C.KELAS_DBZ)[:2] + [C.BATAS_EKSTREM]
print(f"Ambang: sedang >= {BATAS_KELAS[0]}, lebat >= {BATAS_KELAS[1]}, ekstrem >= {BATAS_KELAS[2]} dBZ")

# ---------------- kalibrasi ----------------
if not os.path.exists(C.CAL_FILE):
    sys.exit("kalibrasi.json belum ada. Jalankan dulu: python kalibrasi.py")
cal = json.load(open(C.CAL_FILE))
CX, CY, KMX, KMY = cal["cx"], cal["cy"], cal["kmx"], cal["kmy"]

x1 = int(round(CX - C.HALF_KM / KMX))
x2 = int(round(CX + C.HALF_KM / KMX))
y1 = int(round(CY - C.HALF_KM / KMY))
y2 = int(round(CY + C.HALF_KM / KMY))
H, W = y2 - y1, x2 - x1
PX_KM2 = KMX * KMY


def px2km(px, py):
    return (px - CX) * KMX, -(py - CY) * KMY


def km2ll(x, y):
    lat = C.RADAR_LAT + np.asarray(y) / 111.32
    lon = C.RADAR_LON + np.asarray(x) / (111.32 * np.cos(np.radians(C.RADAR_LAT)))
    return lat, lon


xx, yy = np.meshgrid(np.arange(x1, x2), np.arange(y1, y2))
Xkm, Ykm = px2km(xx, yy)
Rkm = np.hypot(Xkm, Ykm)
VALID = (Rkm > C.CLUTTER_KM) & (Rkm < C.HALF_KM)

lat_t, lon_l = km2ll(*px2km(x1, y1))
lat_b, lon_r = km2ll(*px2km(x2, y2))
EXTENT = [float(lon_l), float(lon_r), float(lat_b), float(lat_t)]

# ---------------- tabel warna -> dBZ ----------------
cmap = None
for nama in ("NWSRef", "pyart_NWSRef"):
    try:
        cmap = plt.get_cmap(nama)
        break
    except ValueError:
        pass
if cmap is None:
    sys.exit("Colormap NWSRef tidak ditemukan. Cek instalasi arm_pyart.")

VALS = np.linspace(-20, 57, 309)   # sampai 57 supaya garis hitam tidak cocok dgn ujung colorbar
LUT = cmap((VALS + 20) / 80)[:, :3] * 255
TREE = cKDTree(LUT)


def dbz_dari_warna(path):
    bgr = cv2.imread(path)
    if bgr is None:
        raise IOError(f"Gagal membaca {path}")
    if bgr.shape[1] != cal["lebar"] or bgr.shape[0] != cal["tinggi"]:
        raise ValueError("Ukuran gambar berbeda dari gambar kalibrasi")
    crop = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)[y1:y2, x1:x2]
    jarak, idx = TREE.query(crop.reshape(-1, 3).astype(float))
    dbz = VALS[idx].reshape(H, W)
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)
    buang = (jarak.reshape(H, W) > C.DIST_WARNA) | (hsv[..., 1] < 50) | (hsv[..., 2] < 70)
    dbz[buang] = np.nan
    dbz[dbz < C.DBZ_MIN] = np.nan
    dbz[~VALID] = np.nan
    return dbz


# ---------------- proses semua citra ----------------
files = sorted(glob.glob(os.path.join(C.INPUT_DIR, "*.png")))
if not files:
    sys.exit(f"Tidak ada PNG di '{C.INPUT_DIR}'. Cek INPUT_DIR di config.py")
print(f"Total citra: {len(files)}")

maks = np.full((H, W), np.nan)
frek = np.zeros((H, W), int)
waktu, luas_ek, ek_masks, hari = [], [], [], ""
waktu_iso, dbz_list = [], []          # dipakai wilayah.py (ringkasan per kabupaten/kota)
dbz_contoh, f_contoh, paling_ekstrem = None, files[0], -1

for f in files:
    nama = os.path.basename(f)
    m = re.search(r"(\d{8})_(\d{2})(\d{2})(\d{2})WIB_(\w+)", nama)
    waktu.append(f"{m.group(2)}:{m.group(3)}" if m else nama[:8])
    waktu_iso.append(f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:8]}T"
                     f"{m.group(2)}:{m.group(3)}:{m.group(4)}+07:00" if m else None)
    if m:
        hari = f"{m.group(5)}, {m.group(1)[6:8]}-{m.group(1)[4:6]}-{m.group(1)[:4]}"
    d = dbz_dari_warna(f)
    dbz_list.append(d.astype(np.float32))
    maks = np.fmax(maks, d)
    ek = np.nan_to_num(d, nan=0) >= C.BATAS_EKSTREM
    frek += ek
    ek_masks.append(ek)
    luas_ek.append(ek.sum() * PX_KM2)
    if ek.sum() > paling_ekstrem:
        paling_ekstrem, dbz_contoh, f_contoh = ek.sum(), d, f

print("Selesai membaca. Membuat peta...")


# ---------------- peta dasar ----------------
def buat_peta():
    try:
        import cartopy.crs as ccrs
        import cartopy.feature as cf
        fig = plt.figure(figsize=(9, 9))
        ax = plt.axes(projection=ccrs.PlateCarree())
        ax.set_extent(EXTENT, crs=ccrs.PlateCarree())
        ax.add_feature(cf.LAND, facecolor="#f2efe6")
        ax.add_feature(cf.OCEAN, facecolor="#dceaf5")
        ax.add_feature(cf.COASTLINE, linewidth=1)
        ax.add_feature(cf.BORDERS, linewidth=0.6)
        ax.gridlines(draw_labels=True, linewidth=0.3, linestyle="--")
        return fig, ax, {"transform": ccrs.PlateCarree()}
    except Exception:
        print("  (cartopy tidak tersedia, memakai peta lat/lon polos)")
        fig, ax = plt.subplots(figsize=(9, 9))
        ax.set_xlim(EXTENT[0], EXTENT[1])
        ax.set_ylim(EXTENT[2], EXTENT[3])
        ax.set_aspect(1 / np.cos(np.radians(C.RADAR_LAT)))
        ax.grid(ls="--", lw=0.3)
        ax.set_xlabel("Bujur")
        ax.set_ylabel("Lintang")
        return fig, ax, {}


def tandai_radar(ax, kw):
    ax.plot(C.RADAR_LON, C.RADAR_LAT, "k^", ms=10, **kw)
    t = np.linspace(0, 2 * np.pi, 300)
    for r in (50, 100, 150, 200):
        lat, lon = km2ll(r * np.cos(t), r * np.sin(t))
        ax.plot(lon, lat, "k-", lw=0.4, alpha=0.5, **kw)


# ---------------- peta 1: kelas intensitas maksimum ----------------
WARNA = ["#2ecc40", "#ffdc00", "#ff4136", "#b10dc9"]
LABEL = [f"Ringan {C.DBZ_MIN}-{BATAS_KELAS[0]}", f"Sedang {BATAS_KELAS[0]}-{BATAS_KELAS[1]}",
         f"Lebat {BATAS_KELAS[1]}-{BATAS_KELAS[2]}", f"Ekstrem ≥{BATAS_KELAS[2]} dBZ"]
kelas = np.digitize(maks, BATAS_KELAS).astype(float)
kelas[np.isnan(maks)] = np.nan

fig, ax, kw = buat_peta()
ax.imshow(np.ma.masked_invalid(kelas), extent=EXTENT, origin="upper",
          cmap=ListedColormap(WARNA), vmin=0, vmax=3, alpha=0.8, **kw)
tandai_radar(ax, kw)
ax.legend(handles=[mpatches.Patch(color=c, label=l) for c, l in zip(WARNA, LABEL)] +
          [plt.Line2D([], [], marker="^", color="k", ls="", label="Radar")], loc="upper right")
ax.set_title(f"Peta Klasifikasi Intensitas Maksimum\n{hari}, {waktu[0]}-{waktu[-1]} WIB")
fig.savefig(os.path.join(C.OUTPUT_DIR, "peta_klasifikasi_maks.png"), dpi=150, bbox_inches="tight")

# ---------------- peta 2: frekuensi kejadian ekstrem ----------------
fr = np.where(frek >= C.MIN_FREKUENSI, frek, np.nan)
fig, ax, kw = buat_peta()
im = ax.imshow(np.ma.masked_invalid(fr), extent=EXTENT, origin="upper",
               cmap="hot_r", alpha=0.9, **kw)
plt.colorbar(im, ax=ax, shrink=0.7, label=f"Jumlah citra dengan ≥{C.BATAS_EKSTREM} dBZ")
tandai_radar(ax, kw)
ax.set_title(f"Frekuensi Kejadian Ekstrem (≥{C.BATAS_EKSTREM} dBZ)")
fig.savefig(os.path.join(C.OUTPUT_DIR, "peta_frekuensi_ekstrem.png"), dpi=150, bbox_inches="tight")

# ---------------- grafik luas ekstrem vs waktu ----------------
fig, ax = plt.subplots(figsize=(12, 4))
ax.bar(waktu, luas_ek, color="crimson")
ax.set_ylabel(f"Luas ≥{C.BATAS_EKSTREM} dBZ (km²)")
ax.set_title("Perkembangan luas area ekstrem")
plt.xticks(rotation=90)
fig.tight_layout()
fig.savefig(os.path.join(C.OUTPUT_DIR, "luas_ekstrem_waktu.png"), dpi=150)

# ---------------- pembanding citra asli vs klasifikasi ----------------
asli = cv2.cvtColor(cv2.imread(f_contoh), cv2.COLOR_BGR2RGB)[y1:y2, x1:x2]
kls = np.digitize(dbz_contoh, BATAS_KELAS).astype(float)
kls[np.isnan(dbz_contoh)] = np.nan
fig, ax = plt.subplots(1, 2, figsize=(14, 7))
ax[0].imshow(asli)
ax[0].set_title("Citra asli (dipotong)")
ax[1].imshow(np.ma.masked_invalid(kls), cmap=ListedColormap(WARNA), vmin=0, vmax=3)
ax[1].set_title("Hasil klasifikasi warna")
for a in ax:
    a.axis("off")
fig.suptitle(os.path.basename(f_contoh))
fig.tight_layout()
fig.savefig(os.path.join(C.OUTPUT_DIR, "cek_klasifikasi.png"), dpi=130)

# ---------------- lokasi area ekstrem ----------------
mask = (frek >= C.MIN_FREKUENSI).astype(np.uint8)
mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
n, lab, stats, cent = cv2.connectedComponentsWithStats(mask)
ARAH = ["Utara", "Timur Laut", "Timur", "Tenggara", "Selatan", "Barat Daya", "Barat", "Barat Laut"]

baris = []
for i in range(1, n):
    luas = stats[i, cv2.CC_STAT_AREA] * PX_KM2
    if luas < C.MIN_LUAS_KM2:
        continue
    cxk, cyk = px2km(cent[i][0] + x1, cent[i][1] + y1)
    lat, lon = km2ll(cxk, cyk)
    brg = (np.degrees(np.arctan2(cxk, cyk)) + 360) % 360
    ada = [k for k, e in enumerate(ek_masks) if (e & (lab == i)).any()]
    if not ada:
        continue
    baris.append([len(baris) + 1, round(float(lat), 3), round(float(lon), 3),
                  round(float(np.hypot(cxk, cyk)), 1), ARAH[int((brg + 22.5) // 45) % 8],
                  round(float(luas)), waktu[ada[0]], waktu[ada[-1]], len(ada)])

kepala = ["No", "Lat", "Lon", "Jarak_km", "Arah_dari_radar", "Luas_km2",
          "Mulai_WIB", "Selesai_WIB", "Jumlah_citra"]
with open(os.path.join(C.OUTPUT_DIR, "area_ekstrem.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(kepala)
    w.writerows(baris)

print("\nArea kejadian ekstrem:")
print(" | ".join(kepala))
for b in baris:
    print(" | ".join(str(v) for v in b))
if not baris:
    print("(tidak ada area lolos filter; turunkan MIN_FREKUENSI / MIN_LUAS_KM2 di config.py)")

# ---------------- ringkasan per kabupaten/kota (untuk dashboard) ----------------
try:
    import wilayah   # ringkasan per kabupaten/kota (file wilayah.py)
    LAT, LON = km2ll(Xkm, Ykm)
    wilayah.jalankan(dbz_list, waktu, waktu_iso, LAT, LON, Rkm, VALID, PX_KM2, EXTENT, hari, C.OUTPUT_DIR)
except SystemExit as e:      # mis. file batas wilayah belum ada: hasil lain tetap aman
    print(f"\n[Ringkasan wilayah dilewati] {e}")
except ImportError as e:     # mis. geopandas belum terpasang
    print(f"\n[Ringkasan wilayah dilewati, library belum terpasang] {e}")

print(f"\nSemua hasil ada di folder '{C.OUTPUT_DIR}'")
plt.show()