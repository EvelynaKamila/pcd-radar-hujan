import os

BASE = os.path.dirname(os.path.abspath(__file__))

# ---------- Lokasi file ----------
INPUT_DIR = os.path.join(BASE, "DATA", "hasil_radar", "ppi_single")
OUTPUT_DIR = os.path.join(BASE, "output")
CAL_FILE = os.path.join(BASE, "kalibrasi.json")

# ---------- Kalibrasi gambar ----------
RING_KM = 200      # radius lingkaran terluar yang diklik di kalibrasi.py (km)
HALF_KM = 245      # area analisis: +/- sekian km dari radar

# ---------- Lokasi radar (perkiraan, ganti dengan nilai dari file .h5) ----------
RADAR_LAT = -7.38
RADAR_LON = 112.79

# ---------- Klasifikasi (skala BMKG) ----------
KELAS_DBZ = (35, 45)        # sedang >= 35, lebat >= 45
BATAS_EKSTREM = 55          # ekstrem >= 55
DBZ_MIN = 15                # di bawah ini dianggap noise
DIST_WARNA = 45             # toleransi kecocokan warna (makin kecil makin ketat)
CLUTTER_KM = 15             # area dekat radar diabaikan

# ---------- Deteksi area ekstrem (>= BATAS_EKSTREM, yaitu 55 dBZ) ----------
MIN_FREKUENSI = 2           # piksel harus ekstrem minimal di sekian citra
MIN_LUAS_KM2 = 20           # area lebih kecil dari ini diabaikan

# ---------- Ringkasan per kabupaten/kota (wilayah.py) ----------
# Batas wilayah: GADM level 2 Indonesia (GeoJSON), taruh di folder DATA.
WILAYAH_FILE = os.path.join(BASE, "DATA", "gadm41_IDN_2.json")
WILAYAH_CACHE = os.path.join(BASE, "DATA", "wilayah_sekitar_radar.geojson")  # dibuat otomatis
KOL_NAMA = "NAME_2"          # kolom nama kabupaten/kota di file GADM
KOL_PROVINSI = "NAME_1"
KOL_TIPE = "TYPE_2"
PROVINSI_SAJA = None         # mis. ["Jawa Timur"] untuk membatasi; None = semua yang terjangkau radar
SERTAKAN_LAUT = True         # tampilkan juga "Perairan / laut" bila ada echo lebat di laut

MIN_LUAS_LEBAT_KM2 = 10      # wilayah dianggap lebat di satu citra bila luas >= 45 dBZ minimal segini
MIN_LUAS_EKSTREM_KM2 = 4     # idem untuk >= 55 dBZ
GAP_EPISODE_MENIT = 15       # jeda lebih lama dari ini = dianggap kejadian terpisah
INTERVAL_DEFAULT_MENIT = 6   # dipakai bila jam tidak terbaca dari nama file
JARAK_JAUH_KM = 150          # lebih jauh dari ini diberi catatan "bisa terbaca lebih rendah"

# Penyaringan noise untuk ringkasan wilayah:
#   "frekuensi" = piksel harus >= 45 / >= 55 dBZ di minimal MIN_FREKUENSI citra (ketat, cocok untuk sel diam)
#   "klaster"   = cukup satu citra, asal membentuk gumpalan >= KLASTER_MIN_PIKSEL piksel
#                 (lebih peka untuk sel yang bergerak cepat; echo ekstrem lebih mudah terdeteksi)
FILTER_PIKSEL = "frekuensi"
KLASTER_MIN_PIKSEL = 3