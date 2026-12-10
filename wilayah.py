"""Ringkasan kejadian hujan sedang / lebat / ekstrem per kabupaten/kota dari citra radar.

Dipanggil dari analisis.py:  wilayah.jalankan(...)

Kebutuhan : pip install geopandas shapely pyogrio
Data batas: GADM level 2 Indonesia (gadm41_IDN_2.json) di folder DATA.
            Pertama kali dijalankan, file besar itu dipotong ke sekitar radar dan
            disederhanakan, lalu disimpan sebagai cache (WILAYAH_CACHE) supaya run
            berikutnya cepat. Hapus file cache kalau HALF_KM / posisi radar diubah.

Definisi (semua bisa diatur di config.py; skala BMKG: 35 / 45 / 55 dBZ):
  sedang  = reflektivitas >= C.KELAS_DBZ[0]  (35 dBZ)
  lebat   = reflektivitas >= C.KELAS_DBZ[1]  (45 dBZ)
  ekstrem = reflektivitas >= C.BATAS_EKSTREM (55 dBZ)
  Status wilayah pada satu citra = kelas tertinggi yang luasnya cukup
  (MIN_LUAS_SEDANG_KM2 / MIN_LUAS_LEBAT_KM2 / MIN_LUAS_EKSTREM_KM2).
  Piksel kelas lebat dan ekstrem disaring noise dulu (lihat FILTER_PIKSEL).
"""
import csv
import json
import os
import re
import sys
from datetime import datetime

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap

import config as C


def _cfg(nama, default):
    return getattr(C, nama, default)


WILAYAH_FILE = _cfg("WILAYAH_FILE", os.path.join(C.BASE, "DATA", "gadm41_IDN_2.json"))
WILAYAH_CACHE = _cfg("WILAYAH_CACHE", os.path.join(C.BASE, "DATA", "wilayah_sekitar_radar.geojson"))
KOL_NAMA = _cfg("KOL_NAMA", "NAME_2")
KOL_PROVINSI = _cfg("KOL_PROVINSI", "NAME_1")
KOL_TIPE = _cfg("KOL_TIPE", "TYPE_2")
PROVINSI_SAJA = _cfg("PROVINSI_SAJA", None)          # mis. ["Jawa Timur"]; None = semua
SERTAKAN_LAUT = _cfg("SERTAKAN_LAUT", True)
MIN_LUAS_SEDANG_KM2 = _cfg("MIN_LUAS_SEDANG_KM2", 20)
MIN_LUAS_LEBAT_KM2 = _cfg("MIN_LUAS_LEBAT_KM2", 10)
MIN_LUAS_EKSTREM_KM2 = _cfg("MIN_LUAS_EKSTREM_KM2", 4)
GAP_EPISODE_MENIT = _cfg("GAP_EPISODE_MENIT", 15)    # jeda lebih lama = episode baru
INTERVAL_DEFAULT_MENIT = _cfg("INTERVAL_DEFAULT_MENIT", 6)
JARAK_JAUH_KM = _cfg("JARAK_JAUH_KM", 150)
MIN_TERCAKUP_PERSEN = _cfg("MIN_TERCAKUP_PERSEN", 70)   # di bawah ini diberi catatan cakupan
FILTER_PIKSEL = _cfg("FILTER_PIKSEL", "frekuensi")   # "frekuensi" (piksel harus muncul di >=MIN_FREKUENSI citra)
KLASTER_MIN_PIKSEL = _cfg("KLASTER_MIN_PIKSEL", 3)   # atau "klaster" (gumpalan >= sekian piksel dalam 1 citra)

WARNA_SEDANG = "#ffdc00"
WARNA_LEBAT = "#ff4136"
WARNA_EKSTREM = "#b10dc9"
NAMA_STATUS = {0: "Ringan/tidak ada", 1: "Sedang", 2: "Lebat", 3: "Ekstrem"}
WARNA_STATUS = {"Ringan/tidak ada": "#f2efe6", "Sedang": WARNA_SEDANG, "Lebat": WARNA_LEBAT,
                "Ekstrem": WARNA_EKSTREM}
RANGKING = {"Ekstrem": 3, "Lebat": 2, "Sedang": 1}

CATATAN = [
    "Nilai dBZ dibaca dari warna gambar PPI (bukan data mentah), jadi hanya perkiraan.",
    "Resolusi waktu mengikuti interval citra (sekitar 6 menit); jam mulai/selesai "
    "adalah citra pertama/terakhir yang terdeteksi.",
    f"Echo >={C.KELAS_DBZ[1]} / >={C.BATAS_EKSTREM} dBZ yang tidak lolos penyaringan noise tidak dihitung. "
    f"Kalau ada echo >={C.BATAS_EKSTREM} dBZ yang tidak lolos, dicatat sebagai 'ekstrem sesaat' "
    "(belum terkonfirmasi sebagai ekstrem).",
    "Batas wilayah dari GADM; posisi piksel diperkirakan dari kalibrasi lingkaran "
    "jarak, sehingga dekat batas kabupaten bisa meleset beberapa km.",
    f"Area <= {C.CLUTTER_KM} km dari radar dikosongkan (ground clutter) dan di tepi jauh (>{JARAK_JAUH_KM} km) "
    "intensitas bisa terbaca lebih rendah dari sebenarnya.",
    "Ini intensitas pantulan radar, bukan hasil pengukuran hujan di permukaan.",
]


# ====================================================================== batas wilayah
def _impor_geo():
    try:
        import geopandas as gpd
        import shapely  # noqa: F401
    except ImportError:
        sys.exit("Install dulu: pip install geopandas shapely pyogrio")
    return gpd


def _kol(gdf, nama):
    if nama and nama in gdf.columns:
        return gdf[nama].astype(str).fillna("")
    return None


def _nama_tampil(nama, tipe):
    nama, t = nama.strip(), tipe.strip().lower()
    # GADM kadang menulis "KotaPasuruan" (tanpa spasi): buang awalan lama, pasang awalan baru
    inti = re.sub(r"^(?:Kota|Kabupaten|Kab\.?)(?:\s+|(?=[A-Z]))", "", nama)
    if t in ("kota", "kotamadya"):
        return "Kota " + inti
    if t.startswith("kab"):
        return "Kab. " + inti
    return nama


def muat_wilayah(extent):
    gpd = _impor_geo()
    if os.path.exists(WILAYAH_CACHE):
        out = gpd.read_file(WILAYAH_CACHE)
    else:
        if not os.path.exists(WILAYAH_FILE):
            sys.exit(f"File batas wilayah tidak ditemukan: {WILAYAH_FILE}\n"
                     "Unduh gadm41_IDN_2.json (GADM, Indonesia, level 2, GeoJSON), taruh di folder DATA, "
                     "atau ubah WILAYAH_FILE di config.py.")
        print("Membaca batas wilayah (hanya sekali, hasilnya disimpan sebagai cache)...")
        lon0, lon1, lat0, lat1 = extent
        pad = 0.5
        bbox = (lon0 - pad, lat0 - pad, lon1 + pad, lat1 + pad)
        try:
            gdf = gpd.read_file(WILAYAH_FILE, bbox=bbox)
        except Exception:
            gdf = gpd.read_file(WILAYAH_FILE)
        gdf = gdf.to_crs(4326).cx[bbox[0]:bbox[2], bbox[1]:bbox[3]]
        for kol in (KOL_NAMA, KOL_PROVINSI):
            if kol not in gdf.columns:
                sys.exit(f"Kolom '{kol}' tidak ada di file batas wilayah. Kolom yang ada: {list(gdf.columns)}\n"
                         "Sesuaikan KOL_NAMA / KOL_PROVINSI di config.py.")
        tipe = _kol(gdf, KOL_TIPE)
        tipe = tipe if tipe is not None else gdf[KOL_NAMA].astype(str).map(lambda _: "")
        teks = (tipe + " " + (_kol(gdf, "ENGTYPE_2") if "ENGTYPE_2" in gdf.columns else "")).str.lower()
        gdf, tipe = gdf[~teks.str.contains("water|waduk|danau")], tipe[~teks.str.contains("water|waduk|danau")]
        nama = [_nama_tampil(n, t) for n, t in zip(gdf[KOL_NAMA].astype(str), tipe)]
        prov = list(gdf[KOL_PROVINSI].astype(str))
        nama = [f"{n} ({p})" if nama.count(n) > 1 else n for n, p in zip(nama, prov)]
        jenis = ["Kota" if n.startswith("Kota ") else "Kabupaten" for n in nama]
        geom = gdf.geometry.buffer(0).simplify(0.002, preserve_topology=True)
        out = gpd.GeoDataFrame({"nama": nama, "provinsi": prov, "tipe": jenis},
                               geometry=list(geom), crs="EPSG:4326")
        out.to_file(WILAYAH_CACHE, driver="GeoJSON")
        print(f"  cache disimpan: {WILAYAH_CACHE}")
    out["nama"] = out["nama"].str.replace(r"^Kota Kota(?=[A-Z])", "Kota ", regex=True)   # cache lama
    if PROVINSI_SAJA:
        out = out[out["provinsi"].isin(PROVINSI_SAJA)]
    if len(out) == 0:
        sys.exit("Tidak ada wilayah yang cocok. Cek PROVINSI_SAJA atau hapus file cache lalu jalankan ulang.")
    return out.reset_index(drop=True)


def _contains(geom, lon, lat):
    try:
        import shapely
        return shapely.contains_xy(geom, lon, lat)
    except AttributeError:                      # shapely 1.x
        from shapely import vectorized
        return vectorized.contains(geom, lon, lat)


def buat_label(gdf, lat, lon):
    """Peta H x W berisi nomor wilayah tiap piksel; piksel di luar daratan = len(gdf) (laut)."""
    n = len(gdf)
    lab = np.full(lat.shape, n, np.int16)
    for i, geom in enumerate(gdf.geometry):
        if geom is None or geom.is_empty:
            continue
        x0, y0, x1, y1 = geom.bounds
        idx = np.nonzero((lon >= x0) & (lon <= x1) & (lat >= y0) & (lat <= y1))
        if idx[0].size == 0:
            continue
        ok = _contains(geom, lon[idx], lat[idx])
        lab[idx[0][ok], idx[1][ok]] = i
    return lab


def luas_km2(gdf):
    try:
        return (gdf.to_crs(epsg=32749).area / 1e6).to_numpy()     # UTM 49S, cukup untuk perkiraan
    except Exception:
        return np.full(len(gdf), np.nan)


# ====================================================================== hitung
def saring_dbz(dbz_list):
    """Piksel kelas lebat / ekstrem yang tidak lolos filter diturunkan tepat di bawah batasnya."""
    b_leb, b_ek, n = C.KELAS_DBZ[1], C.BATAS_EKSTREM, C.MIN_FREKUENSI
    f_leb = np.zeros(dbz_list[0].shape, np.int16)
    f_ek = np.zeros_like(f_leb)
    hasil = []
    if FILTER_PIKSEL == "klaster":
        import cv2

        def klaster(mask):
            n_k, lab_k, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
            ok = np.zeros(n_k, bool)
            ok[1:] = st[1:, cv2.CC_STAT_AREA] >= KLASTER_MIN_PIKSEL
            return ok[lab_k]

        with np.errstate(invalid="ignore"):
            for d in dbz_list:
                e = np.array(d, dtype=np.float32, copy=True)
                e[(e >= b_leb) & ~klaster(e >= b_leb)] = b_leb - 0.25
                e[(e >= b_ek) & ~klaster(e >= b_ek)] = b_ek - 0.25
                hasil.append(e)
        return hasil
    with np.errstate(invalid="ignore"):
        for d in dbz_list:
            f_leb += (d >= b_leb)
            f_ek += (d >= b_ek)
        for d in dbz_list:
            e = np.array(d, dtype=np.float32, copy=True)
            e[(e >= b_leb) & (f_leb < n)] = b_leb - 0.25
            e[(e >= b_ek) & (f_ek < n)] = b_ek - 0.25
            hasil.append(e)
    return hasil


def hitung_per_citra(d_list, lab, nreg, px_km2):
    T = len(d_list)
    b_sed, b_leb, b_ek = C.KELAS_DBZ[0], C.KELAS_DBZ[1], C.BATAS_EKSTREM
    dbz = np.full((T, nreg), np.nan)
    a_sed = np.zeros((T, nreg))
    a_leb = np.zeros((T, nreg))
    a_ek = np.zeros((T, nreg))
    flat = lab.ravel().astype(np.intp)
    for t, d in enumerate(d_list):
        v = d.ravel()
        ok = ~np.isnan(v)
        lk, vk = flat[ok], v[ok]
        mx = np.full(nreg, -np.inf)
        np.maximum.at(mx, lk, vk)
        mx[np.isinf(mx)] = np.nan
        dbz[t] = mx
        a_sed[t] = np.bincount(lk[vk >= b_sed], minlength=nreg) * px_km2
        a_leb[t] = np.bincount(lk[vk >= b_leb], minlength=nreg) * px_km2
        a_ek[t] = np.bincount(lk[vk >= b_ek], minlength=nreg) * px_km2
    return dbz, a_sed, a_leb, a_ek


def cari_episode(aktif, t_menit, gap_menit):
    idx = np.flatnonzero(aktif)
    if idx.size == 0:
        return []
    eps, awal, prev = [], idx[0], idx[0]
    for i in idx[1:]:
        if t_menit[i] - t_menit[prev] > gap_menit:
            eps.append((int(awal), int(prev)))
            awal = i
        prev = i
    eps.append((int(awal), int(prev)))
    return eps


def _fmt_ep(waktu, a, b):
    return waktu[a] if a == b else f"{waktu[a]}-{waktu[b]}"


def _menit(waktu_iso, n):
    try:
        dt = [datetime.fromisoformat(w) for w in waktu_iso]
        return np.array([(d - dt[0]).total_seconds() / 60 for d in dt])
    except Exception:
        return np.arange(n) * float(INTERVAL_DEFAULT_MENIT)


def bangun_hasil(d_list, d_raw, lab, nama, provinsi, tipe, luas_wil, waktu, waktu_iso, t_menit, px_km2, rkm, valid):
    """d_list = dBZ setelah penyaringan (untuk status), d_raw = dBZ asli (untuk nilai dBZ maks)."""
    nreg = len(nama)
    laut = nreg - 1
    _, a_sed, a_leb, a_ek = hitung_per_citra(d_list, lab, nreg, px_km2)
    dbz, _, _, a_ek_raw = hitung_per_citra(d_raw, lab, nreg, px_km2)

    akt_ek = a_ek >= MIN_LUAS_EKSTREM_KM2
    akt_leb = (a_leb >= MIN_LUAS_LEBAT_KM2) | akt_ek          # ekstrem otomatis juga lebat
    akt_sed = (a_sed >= MIN_LUAS_SEDANG_KM2) | akt_leb        # lebat otomatis juga sedang
    if not SERTAKAN_LAUT:
        akt_ek[:, laut] = akt_leb[:, laut] = akt_sed[:, laut] = False
    S = akt_sed.astype(int) + akt_leb.astype(int) + akt_ek.astype(int)    # 0 / 1 sedang / 2 lebat / 3 ekstrem
    KELAS = (("Sedang", akt_sed, a_sed), ("Lebat", akt_leb, a_leb), ("Ekstrem", akt_ek, a_ek))

    lv = lab[valid].astype(np.intp)
    px_valid = np.bincount(lv, minlength=nreg)
    jarak = np.bincount(lv, weights=rkm[valid], minlength=nreg) / np.maximum(px_valid, 1)
    tercakup = px_valid * px_km2

    ringkasan, episode = [], []
    for r in range(nreg):
        t_sed = np.flatnonzero(akt_sed[:, r])
        if t_sed.size == 0:
            continue
        info = {}
        for kelas, akt, a in KELAS:
            t = np.flatnonzero(akt[:, r])
            if t.size == 0:
                continue
            eps = cari_episode(akt[:, r], t_menit, GAP_EPISODE_MENIT)
            for i0, i1 in eps:
                pk = i0 + int(np.argmax(a[i0:i1 + 1, r]))
                episode.append({
                    "wilayah": nama[r], "provinsi": provinsi[r], "kelas": kelas,
                    "mulai": waktu[i0], "puncak": waktu[pk], "selesai": waktu[i1],
                    "durasi_menit": round(float(t_menit[i1] - t_menit[i0])),
                    "jumlah_citra": int(akt[i0:i1 + 1, r].sum()),
                    "dbz_maks": round(float(np.nanmax(dbz[i0:i1 + 1, r])), 1),
                    "luas_maks_km2": round(float(a[i0:i1 + 1, r].max()), 1),
                    "mulai_iso": waktu_iso[i0], "selesai_iso": waktu_iso[i1],
                })
            info[kelas] = {"t": t, "eps": eps, "pk": int(np.argmax(a[:, r])),
                           "luas": round(float(a[:, r].max()), 1)}

        top = "Ekstrem" if "Ekstrem" in info else "Lebat" if "Lebat" in info else "Sedang"
        i_dbz = int(t_sed[np.nanargmax(dbz[t_sed, r])])
        ter_pct = None
        if r != laut and np.isfinite(luas_wil[r]) and luas_wil[r] > 0:
            ter_pct = min(100.0, 100 * tercakup[r] / luas_wil[r])

        # echo kelas ekstrem yang ada tapi tidak lolos penyaringan (belum terkonfirmasi ekstrem)
        t_ses = np.flatnonzero((a_ek_raw[:, r] > 0) & ~akt_ek[:, r])
        sesaat = "; ".join(waktu[t] for t in t_ses) or None

        cat = []
        if sesaat and top != "Ekstrem":
            cat.append(f"ada echo >={C.BATAS_EKSTREM} dBZ sesaat, belum terkonfirmasi ekstrem")
        if jarak[r] > JARAK_JAUH_KM:
            cat.append(f"jauh dari radar (~{jarak[r]:.0f} km), intensitas bisa terbaca lebih rendah")
        if ter_pct is not None and ter_pct < MIN_TERCAKUP_PERSEN:
            cat.append(f"hanya ~{ter_pct:.0f}% wilayah tercakup analisis")
        if info[top]["t"].size == 1:
            cat.append(f"status {top} terdeteksi hanya di 1 citra")

        row = {"wilayah": nama[r], "provinsi": provinsi[r], "tipe": tipe[r], "status": top,
               "dbz_maks": round(float(dbz[i_dbz, r]), 1), "waktu_dbz_maks": waktu[i_dbz],
               "persen_wilayah_lebat_maks": round(100 * info["Lebat"]["luas"] / tercakup[r], 1)
               if "Lebat" in info and tercakup[r] > 0 else None,
               "ekstrem_sesaat": sesaat,
               "jarak_radar_km": round(float(jarak[r])),
               "luas_wilayah_km2": round(float(luas_wil[r])) if np.isfinite(luas_wil[r]) else None,
               "tercakup_persen": round(ter_pct) if ter_pct is not None else None,
               "catatan": "; ".join(cat) or None, "_r": r}
        for kelas in ("Sedang", "Lebat", "Ekstrem"):
            k, inf = kelas.lower(), info.get(kelas)
            row[f"mulai_{k}"] = waktu[inf["t"][0]] if inf else None
            row[f"puncak_{k}"] = waktu[inf["pk"]] if inf else None
            row[f"selesai_{k}"] = waktu[inf["t"][-1]] if inf else None
            row[f"jumlah_citra_{k}"] = int(inf["t"].size) if inf else 0
            row[f"luas_{k}_maks_km2"] = inf["luas"] if inf else None
            row[f"episode_{k}"] = "; ".join(_fmt_ep(waktu, a, b) for a, b in inf["eps"]) if inf else None
        ringkasan.append(row)

    ringkasan.sort(key=lambda x: (-RANGKING[x["status"]], -(x["luas_ekstrem_maks_km2"] or 0),
                                  -(x["luas_lebat_maks_km2"] or 0), -x["luas_sedang_maks_km2"]))
    episode.sort(key=lambda e: (e["mulai"], e["wilayah"]))
    urut = [x["_r"] for x in sorted(ringkasan, key=lambda x: (-RANGKING[x["status"]], x["mulai_sedang"],
                                                              x["wilayah"]))]
    return {"ringkasan": ringkasan, "episode": episode, "S": S, "dbz": dbz,
            "a_sed": a_sed, "a_leb": a_leb, "a_ek": a_ek, "urut": urut}


# ====================================================================== tulis output
def _bersih(o):
    if isinstance(o, dict):
        return {k: _bersih(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_bersih(v) for v in o]
    if isinstance(o, np.generic):
        o = o.item()
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


def _tulis_csv(path, baris, kolom):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:     # utf-8-sig: aman dibuka di Excel
        w = csv.DictWriter(fh, fieldnames=kolom, extrasaction="ignore")
        w.writeheader()
        w.writerows(baris)


def gambar_heatmap(S, waktu, nama, urut, path, judul):
    M = S[:, urut].T
    fig, ax = plt.subplots(figsize=(max(9, 0.28 * len(waktu) + 4), max(3.5, 0.28 * len(urut) + 1.8)))
    ax.imshow(M, aspect="auto", interpolation="nearest", vmin=0, vmax=3,
              cmap=ListedColormap(["#eeeeee", WARNA_SEDANG, WARNA_LEBAT, WARNA_EKSTREM]))
    ax.set_yticks(range(len(urut)))
    ax.set_yticklabels([nama[r] for r in urut], fontsize=8)
    ax.set_xticks(range(len(waktu)))
    ax.set_xticklabels(waktu, rotation=90, fontsize=7)
    ax.set_xticks(np.arange(-0.5, len(waktu), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(urut), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1)
    ax.tick_params(which="minor", length=0)
    ax.set_xlabel("Jam (WIB)")
    ax.set_title(judul)
    ax.legend(handles=[mpatches.Patch(color="#eeeeee", label="Ringan/tidak ada"),
                       mpatches.Patch(color=WARNA_SEDANG, label=f"Sedang ≥{C.KELAS_DBZ[0]} dBZ"),
                       mpatches.Patch(color=WARNA_LEBAT, label=f"Lebat ≥{C.KELAS_DBZ[1]} dBZ"),
                       mpatches.Patch(color=WARNA_EKSTREM, label=f"Ekstrem ≥{C.BATAS_EKSTREM} dBZ")],
              loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def gambar_peta_status(gdf, status, label, extent, path, judul, sesaat=None):
    fig, ax = plt.subplots(figsize=(12, 12))
    ax.set_facecolor("#dceaf5")
    gdf.plot(ax=ax, color=[WARNA_STATUS[s] for s in status], edgecolor="#666666", linewidth=0.5)
    if sesaat is not None and any(sesaat):
        gdf[np.array(sesaat)].plot(ax=ax, facecolor="none", edgecolor=WARNA_EKSTREM,
                                   hatch="///", linewidth=1.2)
    ax.set_xlim(extent[0], extent[1])
    ax.set_ylim(extent[2], extent[3])
    ax.set_aspect(1 / np.cos(np.radians(C.RADAR_LAT)))
    ax.plot(C.RADAR_LON, C.RADAR_LAT, "k^", ms=10)
    pts = gdf.geometry.representative_point()
    for x, y, s, teks in zip(pts.x, pts.y, status, label):
        if extent[0] < x < extent[1] and extent[2] < y < extent[3]:
            kecil = s in ("Ringan/tidak ada", "Sedang")
            ax.annotate(teks, (x, y), ha="center", va="center",
                        fontsize=4.5 if kecil else 5.5, color="black",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.7))
    ax.grid(ls="--", lw=0.3)
    ax.set_xlabel("Bujur")
    ax.set_ylabel("Lintang")
    ax.set_title(judul)
    ax.legend(handles=[mpatches.Patch(color=WARNA_STATUS[k], label=k)
                       for k in ("Ekstrem", "Lebat", "Sedang", "Ringan/tidak ada")] +
              [mpatches.Patch(facecolor="white", edgecolor=WARNA_EKSTREM, hatch="///",
                              label="Ekstrem sesaat (belum terkonfirmasi)"),
               plt.Line2D([], [], marker="^", color="k", ls="", label="Radar")], loc="upper right")
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def tulis_geojson(gdf, ringkasan, S_maks, path):
    peta = {x["wilayah"]: x for x in ringkasan}
    out = gdf[["nama", "provinsi", "tipe", "geometry"]].copy()
    kolom = ["mulai_sedang", "selesai_sedang", "mulai_lebat", "selesai_lebat", "mulai_ekstrem",
             "selesai_ekstrem", "ekstrem_sesaat", "dbz_maks", "luas_sedang_maks_km2",
             "luas_lebat_maks_km2", "luas_ekstrem_maks_km2", "episode_sedang", "episode_lebat",
             "episode_ekstrem"]
    out["status"] = [NAMA_STATUS[int(s)] for s in S_maks]
    for k in kolom:
        out[k] = [peta.get(n, {}).get(k) for n in out["nama"]]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(out.to_json(ensure_ascii=False, drop_id=True))


def tulis_semua(h, waktu, waktu_iso, t_menit, nama, provinsi, out_dir, hari):
    rows, ep = h["ringkasan"], h["episode"]
    kolom_ring = ["wilayah", "provinsi", "tipe", "status", "dbz_maks", "waktu_dbz_maks",
                  "mulai_sedang", "puncak_sedang", "selesai_sedang", "jumlah_citra_sedang",
                  "luas_sedang_maks_km2", "episode_sedang",
                  "mulai_lebat", "puncak_lebat", "selesai_lebat", "jumlah_citra_lebat",
                  "luas_lebat_maks_km2", "persen_wilayah_lebat_maks", "episode_lebat",
                  "mulai_ekstrem", "puncak_ekstrem", "selesai_ekstrem", "jumlah_citra_ekstrem",
                  "luas_ekstrem_maks_km2", "episode_ekstrem", "ekstrem_sesaat",
                  "jarak_radar_km", "luas_wilayah_km2", "tercakup_persen", "catatan"]
    _tulis_csv(os.path.join(out_dir, "ringkasan_harian.csv"), rows, kolom_ring)
    _tulis_csv(os.path.join(out_dir, "episode_wilayah.csv"), ep,
               ["wilayah", "provinsi", "kelas", "mulai", "puncak", "selesai", "durasi_menit",
                "jumlah_citra", "dbz_maks", "luas_maks_km2"])

    S, dbz, a_sed, a_leb, a_ek = h["S"], h["dbz"], h["a_sed"], h["a_leb"], h["a_ek"]
    kron = []
    for r in h["urut"]:
        for t in range(len(waktu)):
            kron.append({"waktu": waktu[t], "waktu_iso": waktu_iso[t], "wilayah": nama[r],
                         "provinsi": provinsi[r], "status": NAMA_STATUS[int(S[t, r])],
                         "dbz_maks": None if np.isnan(dbz[t, r]) else round(float(dbz[t, r]), 1),
                         "luas_sedang_km2": round(float(a_sed[t, r]), 1),
                         "luas_lebat_km2": round(float(a_leb[t, r]), 1),
                         "luas_ekstrem_km2": round(float(a_ek[t, r]), 1)})
    _tulis_csv(os.path.join(out_dir, "kronologi_wilayah.csv"), kron,
               ["waktu", "waktu_iso", "wilayah", "provinsi", "status", "dbz_maks",
                "luas_sedang_km2", "luas_lebat_km2", "luas_ekstrem_km2"])

    dif = np.diff(t_menit)
    meta = {
        "tanggal": waktu_iso[0][:10] if waktu_iso[0] else None, "hari": hari,
        "jam_awal": waktu[0], "jam_akhir": waktu[-1], "zona_waktu": "WIB (UTC+7)",
        "jumlah_citra": len(waktu), "interval_menit": round(float(np.median(dif))) if dif.size else None,
        "batas_sedang_dbz": C.KELAS_DBZ[0], "batas_lebat_dbz": C.KELAS_DBZ[1],
        "batas_ekstrem_dbz": C.BATAS_EKSTREM,
        "radar": {"lat": C.RADAR_LAT, "lon": C.RADAR_LON},
        "jumlah_wilayah_total": len(rows),
        "jumlah_wilayah_per_status": {k: sum(1 for x in rows if x["status"] == k)
                                      for k in ("Ekstrem", "Lebat", "Sedang")},
        "dibuat": datetime.now().isoformat(timespec="seconds"),
    }
    data = {
        "meta": meta,
        "ringkasan": [{k: v for k, v in x.items() if k != "_r"} for x in rows],
        "episode": ep,
        "kronologi": {
            "waktu": waktu, "waktu_iso": waktu_iso,
            "wilayah": {nama[r]: {"status": S[:, r].tolist(), "dbz_maks": dbz[:, r].round(1).tolist(),
                                  "luas_sedang_km2": a_sed[:, r].round(1).tolist(),
                                  "luas_lebat_km2": a_leb[:, r].round(1).tolist(),
                                  "luas_ekstrem_km2": a_ek[:, r].round(1).tolist()} for r in h["urut"]},
        },
        "catatan": CATATAN,
    }
    with open(os.path.join(out_dir, "dashboard_data.json"), "w", encoding="utf-8") as fh:
        json.dump(_bersih(data), fh, ensure_ascii=False, indent=1)

    judul = f"Wilayah dengan hujan sedang/lebat/ekstrem\n{hari}, {waktu[0]}-{waktu[-1]} WIB"
    if h["urut"]:
        gambar_heatmap(S, waktu, nama, h["urut"], os.path.join(out_dir, "heatmap_wilayah_waktu.png"), judul)
    return meta


def cetak_ringkasan(rows):
    if not rows:
        print("\nTidak ada kabupaten/kota yang lolos kriteria sedang/lebat/ekstrem "
              "(turunkan MIN_LUAS_* di config.py bila perlu).")
        return
    print("\nWilayah dengan hujan sedang / lebat / ekstrem (jam WIB, E=Ekstrem L=Lebat S=Sedang):")
    print(f"{'Wilayah':<26}{'Status':<10}{'dBZ':>6}  {'Sedang':<14}{'Lebat':<14}{'Ekstrem':<14}")
    print("-" * 86)

    def jam(x, k):
        a, b = x[f"mulai_{k}"], x[f"selesai_{k}"]
        return "-" if not a else (a if a == b else f"{a}-{b}")

    for x in rows:
        print(f"{x['wilayah'][:25]:<26}{x['status']:<10}{x['dbz_maks']:>6.1f}  "
              f"{jam(x, 'sedang'):<14}{jam(x, 'lebat'):<14}{jam(x, 'ekstrem'):<14}")
        if x.get("catatan"):
            print(f"{'':<26}* {x['catatan']}")


def jalankan(dbz_list, waktu, waktu_iso, lat, lon, rkm, valid, px_km2, extent, hari, out_dir):
    gdf = muat_wilayah(extent)
    n = len(gdf)
    lab = buat_label(gdf, lat, lon)

    # tambahkan satu entri "Laut" di urutan terakhir (label laut = n)
    nama = list(gdf["nama"]) + ["Laut"]
    provinsi = list(gdf["provinsi"]) + [""]
    tipe = list(gdf["tipe"]) + ["Laut"]
    luas_wil = np.append(luas_km2(gdf), np.nan)

    t_menit = _menit(waktu_iso, len(waktu))
    d_filter = saring_dbz(dbz_list)

    h = bangun_hasil(d_filter, dbz_list, lab, nama, provinsi, tipe, luas_wil,
                     waktu, waktu_iso, t_menit, px_km2, rkm, valid)
    cetak_ringkasan(h["ringkasan"])

    meta = tulis_semua(h, waktu, waktu_iso, t_menit, nama, provinsi, out_dir, hari)

    S_maks = h["S"][:, :n].max(axis=0)          # status tertinggi tiap kabupaten/kota
    status = [NAMA_STATUS[int(s)] for s in S_maks]
    judul = f"Status hujan per kabupaten/kota\n{hari}, {waktu[0]}-{waktu[-1]} WIB"

       # label peta = nama + jam mulai-selesai untuk status tertinggi wilayah itu
    peta = {x["wilayah"]: x for x in h["ringkasan"]}
    label = []
    for nm, s in zip(gdf["nama"], status):
        x = peta.get(nm)
        if x and s in ("Sedang", "Lebat", "Ekstrem"):
            k = s.lower()
            a, b = x[f"mulai_{k}"], x[f"selesai_{k}"]
            label.append(f"{nm}\n{a}" if a == b else f"{nm}\n{a}-{b}")
        else:
            label.append(nm)

    sesaat = [bool(peta.get(nm, {}).get("ekstrem_sesaat")) and s != "Ekstrem"
              for nm, s in zip(gdf["nama"], status)]

    gambar_peta_status(gdf, status, label, extent,
                       os.path.join(out_dir, "peta_status_wilayah.png"), judul, sesaat)
    tulis_geojson(gdf, h["ringkasan"], S_maks, os.path.join(out_dir, "wilayah_status.geojson"))
    
    print(f"\nFile dashboard: dashboard_data.json, ringkasan_harian.csv, episode_wilayah.csv, "
          f"kronologi_wilayah.csv, wilayah_status.geojson ({meta['jumlah_wilayah_total']} wilayah)")
    return h