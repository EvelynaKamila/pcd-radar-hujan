# Analisis Citra Radar PPI (Pengolahan Citra Digital)

Klasifikasi warna -> perkiraan dBZ -> peta kejadian ekstrem, dari PNG hasil plot radar.

## Struktur folder

```
D:\VS Code\PCD\
├── .venv\
├── DATA\
│   └── hasil_radar\
│       ├── ppi_single\        <- PNG yang dianalisis (20260330_140222WIB_Senin.png, dst.)
│       └── ppi_3x3\
├── config.py                  <- semua pengaturan
├── kalibrasi.py               <- langkah 1
├── analisis.py                <- langkah 2
├── requirements.txt
└── output\                    <- dibuat otomatis
```

## Menjalankan (terminal VS Code, sudah di (.venv))

```
pip install -r requirements.txt
python kalibrasi.py     # klik 4 titik di lingkaran 200 km: kiri, kanan, atas, bawah
python analisis.py
```

- Kalau `cartopy` gagal terpasang, hapus barisnya dari requirements.txt lalu ulangi.
- Jalankan kalibrasi lewat terminal (bukan Interactive Window) supaya klik di gambar berfungsi.
- Setelah kalibrasi, cek gambar kedua: lingkaran merah putus-putus harus menimpa lingkaran hitam di citra.
- Cek `output\cek_klasifikasi.png`: hasil klasifikasi harus mirip citra asli, dan garis lingkaran hitam
  tidak boleh ikut terklasifikasi sebagai hujan (kalau ikut, perkecil DIST_WARNA di config.py).

## Koordinat radar

`RADAR_LAT` dan `RADAR_LON` di config.py hanya perkiraan. Ambil nilai pastinya dari salah satu file .h5:

```python
import pyart
r = pyart.io.read_cfradial("WSUR-cfradial-volume-2026-03-30-070222.h5")
print(r.latitude["data"][0], r.longitude["data"][0])
```

## Catatan untuk laporan

- Nilai dBZ adalah perkiraan dari warna (nearest color terhadap colorbar NWSRef), bukan data terukur.
- Batas kelas (30/40/50 dBZ) adalah pilihan umum dan bisa diubah di `KELAS_DBZ`.
- Peta berasal dari sweep 0 (elevasi 0.4 derajat), jadi area jauh dari radar mewakili ketinggian lebih tinggi.
- Garis radial lurus pada citra kemungkinan artefak/interferensi. Periksa hasilnya secara visual.
