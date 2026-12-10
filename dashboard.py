import json
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Dashboard Hujan Radar", layout="wide")


def tampil(fig, **kw):
    """Tampilkan grafik plotly dengan latar transparan dan teks terang."""
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(color="#ece8ff"))
    fig.update_geos(bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, theme=None, **kw)


# ---------------------------------------------------------------- konstanta
NM = ["Ringan/tidak ada", "Sedang", "Lebat", "Ekstrem"]
COL = ["#33415c", "#f2c14e", "#e76f51", "#9d4edd"]
SKALA = [[0, COL[0]], [0.25, COL[0]], [0.25, COL[1]], [0.5, COL[1]],
         [0.5, COL[2]], [0.75, COL[2]], [0.75, COL[3]], [1, COL[3]]]
FOLDER_DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

# ---------------------------------------------------------------- CSS
st.markdown("""
<style>
.stApp{background:linear-gradient(180deg,#0b1220 0%,#101c36 100%);background-attachment:fixed;color:#e6edf7}
[data-testid="stHeader"]{background:transparent}
.block-container{padding-top:3.2rem;max-width:1400px}
h1,h2,h3,h4{color:#f1f5fb !important}

/* label, caption, radio: paksa terang */
[data-testid="stWidgetLabel"] *,[data-testid="stRadio"] label *,
[data-testid="stCaptionContainer"] *,[data-testid="stSidebar"] label *{color:#c9d6ec !important}

/* sidebar */
[data-testid="stSidebar"],[data-testid="stSidebar"]>div:first-child{background:#0c1424}
[data-testid="stSidebar"]{border-right:1px solid #1f2d4a}
.side-t{font-size:1.1rem;font-weight:700;color:#fff;margin-bottom:2px}
.side-h{font-size:.72rem;color:#7f93b8;text-transform:uppercase;letter-spacing:.08em;margin:18px 0 2px}

/* input, dropdown, tag */
[data-baseweb="select"]>div,[data-baseweb="input"]>div,[data-baseweb="base-input"]{
  background:#15213a !important;border:1px solid #26385c !important;border-radius:10px !important}
[data-baseweb="select"] *,[data-baseweb="input"] input,input{color:#e6edf7 !important}
[data-baseweb="tag"]{background:#0e7490 !important;border-radius:8px !important}
[data-baseweb="tag"] *{color:#fff !important}
[data-baseweb="popover"] ul{background:#15213a !important}
[data-baseweb="popover"] li{color:#e6edf7 !important}
[data-baseweb="popover"] li:hover{background:#1f3355 !important}
[data-testid="stSlider"] [role="slider"]{background:#38bdf8 !important}
[data-testid="stSliderThumbValue"],[data-testid="stThumbValue"]{color:#7dd3fc !important}

/* header */
.hero{background:linear-gradient(120deg,#13335f 0%,#0f4c75 60%,#0e6b8a 100%);
      padding:22px 28px;border-radius:16px;color:#fff;margin-bottom:18px;
      border:1px solid #234a7a;box-shadow:0 8px 24px rgba(0,0,0,.35)}
.hero .t{font-size:1.6rem;font-weight:800;line-height:1.25}
.hero .s{margin-top:6px;opacity:.9;font-size:.92rem}
.chips{margin-top:14px;display:flex;gap:8px;flex-wrap:wrap}
.chips span{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.2);
            border-radius:99px;padding:3px 13px;font-size:.8rem}

/* kartu KPI */
.kpi{border-radius:14px;padding:14px 16px;color:#fff;background:#141f36;
     border:1px solid #22314f;border-left:5px solid var(--c);
     transition:transform .15s ease, border-color .15s ease}
.kpi:hover{transform:translateY(-3px);border-color:var(--c)}
.kpi .v{font-size:1.9rem;font-weight:800;line-height:1.1;color:#fff}
.kpi .l{font-size:.8rem;color:#9fb2d1;margin-top:2px}

/* tab */
.stTabs [data-baseweb="tab-list"]{gap:6px;border-bottom:1px solid #22314f}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"]{display:none}
.stTabs [data-baseweb="tab"]{border-radius:10px 10px 0 0;padding:8px 18px;background:transparent}
.stTabs [data-baseweb="tab"] *{color:#9fb2d1 !important}
.stTabs [aria-selected="true"]{background:#16294a;border-bottom:2px solid #38bdf8}
.stTabs [aria-selected="true"] *{color:#fff !important;font-weight:700}

/* judul bagian */
.sec{font-size:1.15rem;font-weight:700;color:#f1f5fb;margin:6px 0 2px}
.sub{color:#9fb2d1;font-size:.88rem;margin-bottom:12px}

/* kotak info */
.box{border-radius:14px;padding:12px 18px;margin-bottom:6px;color:#e6edf7;
     background:#141f36;border:1px solid #22314f}
.box b{font-size:1.1rem;color:#fff}
.prov{color:#9fb2d1;margin:0 8px}
.badge{display:inline-block;padding:2px 12px;border-radius:99px;font-weight:700;font-size:.8rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:10px 0}
.cell{background:#101a2f;border:1px solid #22314f;border-radius:10px;padding:10px 12px}
.cl{font-size:.7rem;color:#9fb2d1;text-transform:uppercase;letter-spacing:.05em}
.cv{font-size:.98rem;font-weight:600;color:#fff;margin-top:3px}
.catatan{margin-top:8px;padding:8px 12px;border-radius:10px;background:rgba(251,191,36,.1);
         border:1px solid rgba(251,191,36,.35);color:#fbbf24;font-size:.85rem}

/* daftar wilayah di samping peta */
.side-list{background:#141f36;border:1px solid #22314f;border-radius:12px;padding:12px 14px;
           max-height:620px;overflow-y:auto}
.lh{font-weight:700;border-left:4px solid;padding-left:8px;margin:14px 0 6px;color:#fff;
    display:flex;justify-content:space-between}
.lh:first-child{margin-top:0}
.lh span{color:#9fb2d1;font-weight:600}
.li{font-size:.85rem;color:#c9d6ec;padding:2px 0 2px 12px}
.li.kosong{color:#6b7c9c;font-style:italic}

/* legenda */
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:.85rem;margin:6px 0 8px;color:#c9d6ec}
.legend i{display:inline-block;width:13px;height:13px;border-radius:4px;margin-right:6px;
          vertical-align:-2px;border:1px solid rgba(255,255,255,.4)}

/* tombol dan tabel */
.stDownloadButton button{background:#0e7490;color:#fff;border:none;border-radius:10px;font-weight:600}
.stDownloadButton button:hover{background:#0891b2;color:#fff}
[data-testid="stDataFrame"]{border-radius:12px;overflow:hidden;border:1px solid #22314f}
/* tab metode */
.step{display:flex;gap:14px;background:#141f36;border:1px solid #22314f;border-radius:12px;
      padding:12px 16px;margin-bottom:8px}
.step .no{min-width:30px;height:30px;border-radius:50%;background:#0e7490;color:#fff;font-weight:700;
          display:flex;align-items:center;justify-content:center}
.step .tt{font-weight:700;color:#fff}
.step .dd{color:#c9d6ec;font-size:.88rem;margin-top:3px;line-height:1.5}
.banner{background:#12304a;border:1px solid #1f5a80;border-left:5px solid #38bdf8;border-radius:12px;
        padding:12px 18px;margin-bottom:14px;color:#e6edf7;line-height:1.55}
.script{background:#141f36;border:1px solid #22314f;border-radius:12px;padding:14px 18px;
        color:#dbe6f7;line-height:1.65;font-size:.93rem}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- data
@st.cache_data
def muat(folder):
    with open(os.path.join(folder, "dashboard_data.json"), encoding="utf-8") as f:
        D = json.load(f)
    with open(os.path.join(folder, "wilayah_status.geojson"), encoding="utf-8") as f:
        G = json.load(f)
    return D, G


def jam(x, k):
    a, b = x.get(f"mulai_{k}"), x.get(f"selesai_{k}")
    return "-" if not a else (a if a == b else f"{a}-{b}")


def bangun_df(D, G, t):
    """t = None -> status maksimum seluruh periode; t = indeks citra -> status pada citra itu."""
    rg = {x["wilayah"]: x for x in D["ringkasan"]}
    kw = D["kronologi"]["wilayah"]
    baris = []
    for f in G["features"]:
        p = f["properties"]
        n = p["nama"]
        if t is None:
            kelas = NM.index(p.get("status") or NM[0])
            dbz = rg.get(n, {}).get("dbz_maks")
        else:
            K = kw.get(n)
            kelas = int(K["status"][t]) if K else 0
            dbz = K["dbz_maks"][t] if K else None
        baris.append({"Wilayah": n, "Provinsi": p.get("provinsi"), "Kelas": kelas,
                      "Status": NM[kelas], "dBZ maks": dbz})
    return pd.DataFrame(baris)


# ---------------------------------------------------------------- potongan HTML
def badge(status):
    k = NM.index(status)
    teks = "#fff" if k in (0, 3) else "#111"
    return f'<span class="badge" style="background:{COL[k]};color:{teks}">{status}</span>'


def grid(items):
    sel = "".join(f'<div class="cell"><div class="cl">{l}</div><div class="cv">{v}</div></div>'
                  for l, v in items)
    return f'<div class="grid">{sel}</div>'


def info_x(x):
    """Kotak-kotak info dari satu baris ringkasan."""
    h = grid([("dBZ maks", x["dbz_maks"]),
              ("Waktu dBZ maks", f'{x["waktu_dbz_maks"]} WIB'),
              ("Jarak radar", f'±{x["jarak_radar_km"]} km'),
              ("Sedang", jam(x, "sedang")),
              ("Lebat", jam(x, "lebat")),
              ("Ekstrem", jam(x, "ekstrem")),
              ("Ekstrem sesaat", x.get("ekstrem_sesaat") or "-"),
              ("Episode lebat", x.get("episode_lebat") or "-")])
    if x.get("catatan"):
        h += f'<div class="catatan">Catatan: {x["catatan"]}</div>'
    return h


def daftar_html(df, sesaat=None):
    h = '<div class="side-list">'
    for k in (3, 2, 1):
        sub = df[df["Kelas"] == k].sort_values("Wilayah")
        h += f'<div class="lh" style="border-left-color:{COL[k]}">{NM[k]} <span>{len(sub)}</span></div>'
        if len(sub):
            h += "".join(f'<div class="li">{n}</div>' for n in sub["Wilayah"])
        else:
            h += '<div class="li kosong">Tidak ada</div>'
    if sesaat:
        h += (f'<div class="lh" style="border-left-color:#d8b4fe">Ekstrem sesaat '
              f'<span>{len(sesaat)}</span></div>')
        h += '<div class="li kosong">≥55 dBZ, belum terkonfirmasi</div>'
        h += "".join(f'<div class="li">{n} <span style="color:#9fb2d1">({jam_s})</span></div>'
                     for n, jam_s in sorted(sesaat.items()))
    return h + "</div>"


def judul(teks, sub=None):
    st.markdown(f'<div class="sec">{teks}</div>' + (f'<div class="sub">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)


# ---------------------------------------------------------------- peta
def buat_peta(df, G, radar, sesaat=None):
    fig = px.choropleth(df, geojson=G, locations="Wilayah", featureidkey="properties.nama",
                        color="Kelas", color_continuous_scale=SKALA, range_color=(0, 3),
                        hover_name="Wilayah",
                        hover_data={"Status": True, "dBZ maks": True, "Ekstrem sesaat": True,
                                    "Wilayah": False, "Kelas": False})
    fig.update_traces(marker_line_color="#666", marker_line_width=0.5)
    fig.update_geos(fitbounds="locations", visible=False)
    if sesaat:
        fig.add_trace(go.Choropleth(
            geojson=G, locations=list(sesaat), featureidkey="properties.nama",
            z=[0] * len(sesaat), showscale=False, hoverinfo="skip",
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
            marker_line_color="#d8b4fe", marker_line_width=3))
    if radar:
        fig.add_trace(go.Scattergeo(lon=[radar["lon"]], lat=[radar["lat"]], mode="markers",
                                    marker=dict(symbol="triangle-up", size=13, color="white",
                                                line=dict(color="black", width=1)),
                                    name="Radar", hoverinfo="name", showlegend=False))
    fig.update_layout(coloraxis_showscale=False, margin=dict(l=0, r=0, t=0, b=0), height=620)
    return fig


def buat_animasi(D, G, radar, sesaat_all=None):
    waktu = D["kronologi"]["waktu"]
    d0 = bangun_df(D, G, 0)
    nama = d0["Wilayah"].tolist()

    # trace dasar: geometri dikirim sekali saja
    dasar = go.Choropleth(
        geojson=G, locations=nama, featureidkey="properties.nama",
        z=d0["Kelas"].tolist(), colorscale=SKALA, zmin=0, zmax=3, showscale=False,
        marker_line_color="#666", marker_line_width=0.5,
        text=d0["Status"].tolist(), hovertemplate="%{location}<br>%{text}<extra></extra>")
    fig = go.Figure(data=[dasar])
    nama_s = list(sesaat_all) if sesaat_all else []
    if nama_s:
        fig.add_trace(go.Choropleth(
            geojson=G, locations=nama_s, featureidkey="properties.nama",
            z=[1 if waktu[0] in sesaat_all[n] else 0 for n in nama_s],
            zmin=0, zmax=1, showscale=False, hoverinfo="skip",
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(216,180,254,0.55)"]],
            marker_line_width=0))
    if radar:
        fig.add_trace(go.Scattergeo(lon=[radar["lon"]], lat=[radar["lat"]], mode="markers",
                                    marker=dict(symbol="triangle-up", size=13, color="white",
                                                line=dict(color="black", width=1)),
                                    name="Radar", hoverinfo="name", showlegend=False))

    # tiap frame hanya membawa nilai status (tanpa geometri)
    frames = []
    for i, w in enumerate(waktu):
        d = bangun_df(D, G, i)
        data_f = [go.Choropleth(z=d["Kelas"].tolist(), text=d["Status"].tolist())]
        traces_f = [0]
        if nama_s:
            data_f.append(go.Choropleth(z=[1 if w in sesaat_all[n] else 0 for n in nama_s]))
            traces_f.append(1)
        frames.append(go.Frame(name=w, traces=traces_f, data=data_f))
    fig.frames = frames

    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(
        height=720, margin=dict(l=0, r=0, t=0, b=0),
        updatemenus=[dict(
            type="buttons", direction="left", x=0.0, y=0, xanchor="left", yanchor="top",
            pad=dict(t=40, r=10),
            buttons=[
                dict(label="Putar", method="animate",
                     args=[None, dict(frame=dict(duration=600, redraw=True),
                                      transition=dict(duration=0), fromcurrent=True)]),
                dict(label="Jeda", method="animate",
                     args=[[None], dict(frame=dict(duration=0, redraw=False),
                                        mode="immediate", transition=dict(duration=0))])])],
        sliders=[dict(
            active=0, x=0.14, len=0.86, y=0, xanchor="left", yanchor="top", pad=dict(t=40),
            currentvalue=dict(prefix="Waktu (WIB): "),
            steps=[dict(label=w, method="animate",
                        args=[[w], dict(mode="immediate", frame=dict(duration=0, redraw=True),
                                        transition=dict(duration=0))]) for w in waktu])])
    return fig


def grafik_dbz(K, waktu, meta, tinggi=360, nama_garis=True, sesaat_jam=None):
    fig = go.Figure(go.Bar(x=waktu, y=K["dbz_maks"], marker_color=[COL[int(s)] for s in K["status"]],
                           marker_line_color="#666", marker_line_width=0.4, name="dBZ maks"))
    if sesaat_jam:
        idx = [i for i, w in enumerate(waktu) if w in sesaat_jam and K["dbz_maks"][i] is not None]
        fig.add_trace(go.Scatter(x=[waktu[i] for i in idx], y=[K["dbz_maks"][i] for i in idx],
                                 mode="markers", name="Ekstrem sesaat",
                                 marker=dict(symbol="diamond", size=11, color="#d8b4fe",
                                             line=dict(color="white", width=1))))
    for v, nm in ((meta.get("batas_sedang_dbz", 30), "Sedang"), (meta.get("batas_lebat_dbz", 40), "Lebat"),
                  (meta.get("batas_ekstrem_dbz", 50), "Ekstrem")):
        fig.add_hline(y=v, line_dash="dot", line_color="#888",
                      annotation_text=f"{nm} {v} dBZ" if nama_garis else f"{v} dBZ",
                      annotation_position="top left")
    fig.update_layout(title="dBZ maksimum per citra", yaxis=dict(range=[0, 70], title="dBZ"),
                      xaxis_title="Waktu (WIB)", height=tinggi, margin=dict(t=50, b=10))
    return fig


def grafik_luas(K, waktu, tinggi=360):
    fig = go.Figure()
    for k, nm, c in (("luas_sedang_km2", "Sedang", COL[1]), ("luas_lebat_km2", "Lebat", COL[2]),
                     ("luas_ekstrem_km2", "Ekstrem", COL[3])):
        fig.add_trace(go.Scatter(x=waktu, y=K[k], mode="lines+markers", name=nm, line=dict(color=c)))
    fig.update_layout(title="Luas area per kelas (km²)", height=tinggi, margin=dict(t=50, b=10),
                      xaxis_title="Waktu (WIB)", yaxis_title="km²")
    return fig


# ---------------------------------------------------------------- sidebar
st.sidebar.markdown('<div class="side-t">Pengaturan</div>', unsafe_allow_html=True)
st.sidebar.markdown('<div class="side-h">Sumber data</div>', unsafe_allow_html=True)
folder = st.sidebar.text_input("Folder hasil (output)", FOLDER_DEFAULT)
try:
    D, G = muat(folder)
except FileNotFoundError:
    st.error("File dashboard_data.json atau wilayah_status.geojson tidak ditemukan di folder itu. "
             "Jalankan python analisis.py dulu, atau perbaiki path di sidebar.")
    st.stop()

meta = D.get("meta", {})
waktu = D["kronologi"]["waktu"]
opsi = ["Maksimum (seluruh periode)"] + waktu

st.sidebar.markdown('<div class="side-h">Waktu</div>', unsafe_allow_html=True)
pilih = st.sidebar.select_slider("Waktu citra (WIB)", options=opsi, value=opsi[0])
t = None if pilih == opsi[0] else waktu.index(pilih)

st.sidebar.markdown('<div class="side-h">Filter</div>', unsafe_allow_html=True)
filter_status = st.sidebar.multiselect("Status pada tabel", ["Ekstrem", "Lebat", "Sedang"],
                                       default=["Ekstrem", "Lebat", "Sedang"])
st.sidebar.markdown("---")
st.sidebar.caption("Ambang dBZ: sedang ≥%s, lebat ≥%s, ekstrem ≥%s" % (
    meta.get("batas_sedang_dbz"), meta.get("batas_lebat_dbz"), meta.get("batas_ekstrem_dbz")))

# ---------------------------------------------------------------- header + KPI
chips = [meta.get("hari", ""), f"{meta.get('jam_awal', '')}–{meta.get('jam_akhir', '')} WIB",
         f"{meta.get('jumlah_citra', len(waktu))} citra, interval ±{meta.get('interval_menit', '?')} menit",
         f"Ambang {meta.get('batas_sedang_dbz')}/{meta.get('batas_lebat_dbz')}/{meta.get('batas_ekstrem_dbz')} dBZ"]
chips_html = "".join(f"<span>{c}</span>" for c in chips if c.strip())
st.markdown(
    '<div class="hero"><div class="t">Dashboard Hujan Sedang, Lebat, dan Ekstrem per Kabupaten/Kota</div>'
    '<div class="s">Segmentasi ambang dBZ dan klasifikasi berbasis aturan pada citra radar cuaca</div>'
    f'<div class="chips">{chips_html}</div></div>', unsafe_allow_html=True)

df = bangun_df(D, G, t)
sesaat_all = {x["wilayah"]: [j.strip() for j in x["ekstrem_sesaat"].split(";")]
              for x in D["ringkasan"]
              if x.get("ekstrem_sesaat") and x["status"] != "Ekstrem"
              and x["wilayah"] in set(df["Wilayah"])}
if t is None:
    sesaat = {n: "; ".join(j) for n, j in sesaat_all.items()}
else:
    sesaat = {n: waktu[t] for n, j in sesaat_all.items() if waktu[t] in j}
df["Ekstrem sesaat"] = df["Wilayah"].map(sesaat).fillna("-")
hitung = df["Kelas"].value_counts()
label_waktu = "maks. periode" if t is None else pilih + " WIB"
kpi = [(COL[3], int(hitung.get(3, 0)), f"Wilayah Ekstrem ({label_waktu})"),
       (COL[2], int(hitung.get(2, 0)), f"Wilayah Lebat ({label_waktu})"),
       (COL[1], int(hitung.get(1, 0)), f"Wilayah Sedang ({label_waktu})"),
       ("#38bdf8", meta.get("jumlah_citra", len(waktu)), "Citra radar dianalisis"),
        ("#2dd4bf", len([x for x in D["ringkasan"] if x["wilayah"] != "Laut"]), "Wilayah terdeteksi (total)")]
for kol, (c, v, l) in zip(st.columns(5), kpi):
    kol.markdown(f'<div class="kpi" style="--c:{c}"><div class="v">{v}</div><div class="l">{l}</div></div>',
                 unsafe_allow_html=True)
st.write("")

# ---------------------------------------------------------------- tab
tab0, tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    ["Ringkasan", "Peta", "Detail Wilayah", "Heatmap Waktu",
     "Tabel dan Catatan", "Cari Wilayah", "Metode"])
# ---- Peta
with tab1:
    judul("Peta status hujan per kabupaten/kota",
          "Warna menunjukkan status tertinggi. Atur waktu lewat slider di sidebar, atau putar animasi seluruh citra.")
    mode = st.radio("Mode peta", ["Per waktu (ikuti slider di sidebar)", "Animasi seluruh citra"],
                    horizontal=True, label_visibility="collapsed")
    st.markdown('<div class="legend">' + "".join(
        f'<span><i style="background:{COL[r]}"></i>{NM[r]}</span>' for r in (3, 2, 1, 0)) +
                '<span><i style="background:transparent;border:2px solid #d8b4fe"></i>Ekstrem sesaat (belum terkonfirmasi)</span>'
        '<span>Radar: segitiga putih</span></div>', unsafe_allow_html=True)
    radar = meta.get("radar")
    if mode.startswith("Per waktu"):
        kiri, kanan = st.columns([3, 1])
        with kiri:
                        tampil(buat_peta(df, G, radar, list(sesaat)), key="peta")
        with kanan:
            st.markdown(daftar_html(df, sesaat), unsafe_allow_html=True)
    else:
        tampil(buat_animasi(D, G, radar, sesaat_all), key="peta_anim")
        st.caption("Tekan Putar di bawah peta, atau geser slider waktunya. "
                   "Warna ungu transparan = echo ≥55 dBZ sesaat pada citra itu (belum terkonfirmasi ekstrem).")

# ---- Detail wilayah
with tab2:
    judul("Detail wilayah", "Kronologi intensitas dan luas area untuk satu kabupaten/kota yang terdampak.")
    nama_list = [x["wilayah"] for x in D["ringkasan"]]
    if not nama_list:
        st.info("Tidak ada wilayah yang lolos kriteria.")
    else:
        n = st.selectbox("Pilih wilayah", nama_list)
        x = next(r for r in D["ringkasan"] if r["wilayah"] == n)
        K = D["kronologi"]["wilayah"][n]
        st.markdown(f'<div class="box"><b>{n}</b><span class="prov">{x.get("provinsi", "")}</span>'
                    f'{badge(x["status"])}</div>' + info_x(x), unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            sj = [j.strip() for j in (x.get("ekstrem_sesaat") or "").split(";") if j.strip()]
            tampil(grafik_dbz(K, waktu, meta, sesaat_jam=sj), key="dbz")
        with c2:
            tampil(grafik_luas(K, waktu), key="luas")

# ---- Heatmap
with tab3:
    judul("Heatmap status per wilayah dan waktu", "Setiap baris adalah satu wilayah, setiap kolom satu citra radar.")
    kw = D["kronologi"]["wilayah"]
    nama_h = list(kw.keys())
    fig = go.Figure(go.Heatmap(z=[kw[n]["status"] for n in nama_h], x=waktu, y=nama_h,
                               colorscale=SKALA, zmin=0, zmax=3, showscale=False,
                               xgap=1, ygap=1,
                               hovertemplate="%{y}<br>%{x} WIB<extra></extra>"))
    fig.update_layout(height=max(420, 24 * len(nama_h) + 100), margin=dict(l=0, r=0, t=10, b=0),
                      yaxis=dict(autorange="reversed"), xaxis_title="Waktu (WIB)")
    tampil(fig, key="heat")
    st.caption("Kuning = Sedang, Oranye-merah = Lebat, Ungu = Ekstrem, Biru keabuan = Ringan/tidak ada.")

# ---- Tabel dan catatan
with tab4:
    judul("Ringkasan per wilayah", "Jam kejadian adalah rentang dari citra pertama sampai terakhir yang terdeteksi.")
    ring = pd.DataFrame([{
        "Wilayah": x["wilayah"], "Provinsi": x.get("provinsi"), "Status": x["status"],
        "dBZ maks": x["dbz_maks"], "Waktu dBZ maks": x["waktu_dbz_maks"],
        "Sedang": jam(x, "sedang"), "Lebat": jam(x, "lebat"), "Ekstrem": jam(x, "ekstrem"),
        "Jarak radar (km)": x["jarak_radar_km"], "Catatan": x.get("catatan") or ""}
        for x in D["ringkasan"]])
    if not ring.empty:
        ring = ring[ring["Status"].isin(filter_status)]
    ka, kb = st.columns([3, 1])
    with ka:
        cari = st.text_input("Cari wilayah", "", placeholder="Ketik nama kabupaten/kota")
    if cari and not ring.empty:
        ring = ring[ring["Wilayah"].str.contains(cari, case=False)]
    with kb:
        st.write("")
        st.download_button("Unduh tabel (CSV)", ring.to_csv(index=False).encode("utf-8-sig"),
                           "ringkasan_terfilter.csv", "text/csv")
    st.dataframe(ring, hide_index=True)

    st.write("")
    judul("Episode kejadian", "Satu episode berakhir bila jeda antar citra aktif melebihi batas jeda.")
    ep = pd.DataFrame(D["episode"])
    if not ep.empty:
        kelas_ep = st.multiselect("Kelas", ["Sedang", "Lebat", "Ekstrem"], default=["Lebat", "Ekstrem"])
        st.dataframe(ep[ep["kelas"].isin(kelas_ep)].drop(columns=["mulai_iso", "selesai_iso"], errors="ignore"),
                     hide_index=True)

    with st.expander("Catatan metode dan keterbatasan"):
        for c in D.get("catatan", []):
            st.markdown(f"- {c}")

# ---- Cari wilayah
with tab5:
    judul("Cari wilayah", "Mencakup semua kabupaten/kota di peta, termasuk yang tidak terdampak.")
    semua = sorted(df["Wilayah"].tolist())
    ca, cb = st.columns([1, 1])
    with ca:
        kata = st.text_input("Ketik nama kabupaten/kota", placeholder="mis. Malang, Jember, Kota Kediri")
    cocok = [n for n in semua if kata.lower() in n.lower()] if kata else semua

    if not cocok:
        st.warning("Wilayah tidak ditemukan. Coba kata kunci lain.")
    else:
        with cb:
            n = st.selectbox(f"{len(cocok)} wilayah cocok", cocok)
        baris = df[df["Wilayah"] == n].iloc[0]
        x = next((r for r in D["ringkasan"] if r["wilayah"] == n), None)
        K = D["kronologi"]["wilayah"].get(n)
        dbz_now = "-" if pd.isna(baris["dBZ maks"]) else baris["dBZ maks"]

        kiri, kanan = st.columns([1, 1])
        with kiri:
            html = (f'<div class="box"><b>{n}</b><span class="prov">{baris["Provinsi"] or ""}</span></div>'
                    + grid([(f"Status ({label_waktu})", badge(baris["Status"])), ("dBZ", dbz_now)]))
            if x:
                html += ('<div class="sec" style="font-size:1rem;margin-top:14px">Ringkasan seluruh periode</div>'
                         + grid([("Status tertinggi", badge(x["status"]))]) + info_x(x))
            else:
                html += '<div class="catatan">Tidak ada kejadian sedang/lebat/ekstrem di wilayah ini pada periode analisis.</div>'
            st.markdown(html, unsafe_allow_html=True)

        with kanan:
            d1 = df[df["Wilayah"] == n]
            fig = px.choropleth(d1, geojson=G, locations="Wilayah", featureidkey="properties.nama",
                                color="Kelas", color_continuous_scale=SKALA, range_color=(0, 3),
                                hover_name="Wilayah")
            fig.update_traces(marker_line_color="#666", marker_line_width=1)
            fig.update_geos(fitbounds="locations", visible=False)
            fig.update_layout(coloraxis_showscale=False, height=420, margin=dict(l=0, r=0, t=0, b=0))
            tampil(fig, key="peta_cari")

        if K:
            c1, c2 = st.columns(2)
            with c1:
                tampil(grafik_dbz(K, waktu, meta, nama_garis=False), key="dbz_cari")
            with c2:
                tampil(grafik_luas(K, waktu), key="luas_cari")

# ---- Metode
def cfg(nama, default=None):
    """Baca parameter dari config.py (kalau gagal, pakai nilai bawaan)."""
    try:
        import config as C
        return getattr(C, nama, default)
    except Exception:
        return default


with tab6:
    b1 = meta.get("batas_sedang_dbz", 30)
    b2 = meta.get("batas_lebat_dbz", 40)
    b3 = meta.get("batas_ekstrem_dbz", 50)
    mode_f = cfg("FILTER_PIKSEL", "frekuensi")
    min_frek = cfg("MIN_FREKUENSI")
    min_kl = cfg("KLASTER_MIN_PIKSEL", 3)
    l_sed = cfg("MIN_LUAS_SEDANG_KM2", 20)
    l_leb = cfg("MIN_LUAS_LEBAT_KM2", 10)
    l_ek = cfg("MIN_LUAS_EKSTREM_KM2", 4)
    gap = cfg("GAP_EPISODE_MENIT", 15)
    jauh = cfg("JARAK_JAUH_KM", 150)
    interval = meta.get("interval_menit", 6)
    n_citra = meta.get("jumlah_citra", len(waktu))

    judul("Metode analisis", "Ringkasan alur pengolahan dari citra radar sampai status per kabupaten/kota.")
    st.markdown(
        '<div class="banner"><b>Jenis metode:</b> segmentasi berbasis ambang (threshold) pada tingkat piksel, '
        'lalu klasifikasi berbasis aturan (rule-based) pada tingkat kabupaten/kota. '
        'Tidak memakai machine learning, karena tidak ada data latih dan tidak ada proses belajar. '
        'Ambang dan aturan luas ditetapkan manual.</div>', unsafe_allow_html=True)

    if mode_f == "klaster":
        txt_filter = (f"Mode klaster: piksel &ge;{b2} dan &ge;{b3} dBZ hanya dipertahankan bila membentuk gumpalan "
                      f"minimal {min_kl} piksel bertetangga dalam satu citra (analisis connected component). "
                      "Piksel yang tidak lolos diturunkan tepat di bawah batas kelasnya.")
    else:
        txt_filter = (f"Mode frekuensi: piksel &ge;{b2} dan &ge;{b3} dBZ hanya dipertahankan bila muncul pada minimal "
                      f"{min_frek if min_frek else 'beberapa'} citra. Echo yang hanya muncul sekali dianggap noise "
                      "dan diturunkan tepat di bawah batas kelasnya.")

    langkah = [
        ("Pengambilan citra radar",
         f"Citra PPI radar cuaca dibaca berurutan: {n_citra} citra dengan interval sekitar {interval} menit, "
         f"{meta.get('jam_awal', '')} sampai {meta.get('jam_akhir', '')} WIB."),
        ("Ekstraksi nilai dBZ dari warna piksel",
         "Warna tiap piksel pada gambar dikonversi menjadi nilai reflektivitas (dBZ). Karena sumbernya gambar "
         "dan bukan data mentah radar, hasilnya adalah perkiraan."),
        ("Kalibrasi geometri dan masking",
         "Posisi piksel dikonversi ke lintang/bujur memakai kalibrasi lingkaran jarak dengan radar sebagai pusat. "
         "Area sekitar radar (&le;15 km) dikosongkan karena ground clutter."),
        ("Penyaringan noise", txt_filter),
        ("Segmentasi berbasis ambang",
         f"Piksel dikelompokkan menurut intensitas: Sedang &ge;{b1} dBZ, Lebat &ge;{b2} dBZ, Ekstrem &ge;{b3} dBZ."),
        ("Pelabelan wilayah",
         "Batas kabupaten/kota dari GADM level 2. Setiap piksel diberi nomor wilayah dengan uji titik-dalam-poligon, "
         "piksel di luar daratan dianggap laut. Luas area = jumlah piksel &times; luas satu piksel (km&sup2;)."),
        ("Klasifikasi berbasis aturan per citra",
         f"Sebuah wilayah berstatus kelas tertinggi yang luas pikselnya melewati batas minimum: "
         f"Sedang {l_sed} km&sup2;, Lebat {l_leb} km&sup2;, Ekstrem {l_ek} km&sup2;. "
         "Wilayah berstatus Ekstrem otomatis juga dihitung Lebat dan Sedang."),
        ("Agregasi waktu dan episode",
         f"Status wilayah adalah status tertinggi sepanjang periode. Episode adalah rangkaian citra aktif yang "
         f"dipisah oleh jeda lebih dari {gap} menit. Jam mulai dan selesai adalah citra pertama dan terakhir "
         "yang terdeteksi, sedangkan puncak adalah citra dengan luas terbesar."),
        ("Catatan otomatis",
         f"Wilayah diberi catatan bila jaraknya lebih dari {jauh} km dari radar, cakupan analisis di bawah 70%, "
         "status tertingginya hanya terdeteksi di 1 citra, atau ada echo &ge;"
         f"{b3} dBZ sesaat yang belum terkonfirmasi sebagai ekstrem."),
    ]
    st.markdown("".join(
        f'<div class="step"><div class="no">{i}</div><div><div class="tt">{ju}</div>'
        f'<div class="dd">{de}</div></div></div>' for i, (ju, de) in enumerate(langkah, 1)),
        unsafe_allow_html=True)

    st.write("")
    judul("Parameter yang dipakai", "Nilai dibaca dari config.py, jadi otomatis mengikuti pengaturan terbaru.")
    param = pd.DataFrame([
        ("Ambang sedang / lebat / ekstrem", f"{b1} / {b2} / {b3} dBZ", "Batas reflektivitas tiap kelas"),
        ("Luas minimum sedang / lebat / ekstrem", f"{l_sed} / {l_leb} / {l_ek} km²",
         "Luas minimum agar wilayah dianggap masuk kelas itu"),
        ("Mode penyaringan noise", str(mode_f), "frekuensi antar citra atau klaster dalam satu citra"),
        ("Syarat penyaringan",
         f"{min_kl} piksel" if mode_f == "klaster" else (f"{min_frek} citra" if min_frek else "lihat config.py"),
         "Syarat piksel kuat dianggap bukan noise"),
        ("Jeda pemisah episode", f"{gap} menit", "Jeda lebih lama dianggap episode baru"),
        ("Interval citra", f"±{interval} menit", "Resolusi waktu analisis"),
        ("Batas jarak jauh", f"{jauh} km", "Di atas ini intensitas bisa terbaca lebih rendah"),
        ("Sumber batas wilayah", "GADM level 2", "Kabupaten/kota seluruh Indonesia, dipotong ke sekitar radar"),
    ], columns=["Parameter", "Nilai", "Keterangan"])
    st.dataframe(param, hide_index=True)

    st.write("")
    judul("Keterbatasan")
    for c in D.get("catatan", []):
        st.markdown(f"- {c}")

    st.write("")
    judul("Naskah penjelasan singkat", "Bisa dipakai langsung saat presentasi.")
    st.markdown(
        '<div class="script">Analisis ini mengolah citra PPI radar cuaca untuk memetakan wilayah yang mengalami '
        'hujan sedang, lebat, dan ekstrem. Nilai reflektivitas (dBZ) dibaca dari warna piksel citra, lalu posisinya '
        'dikalibrasi ke koordinat geografis. Piksel kemudian disegmentasi dengan ambang '
        f'{b1}, {b2}, dan {b3} dBZ, dan echo yang diduga noise disaring terlebih dahulu. '
        'Setelah itu setiap piksel dipetakan ke batas kabupaten/kota, luas tiap kelas dihitung, dan status '
        'wilayah ditentukan dengan aturan luas minimum. Hasilnya berupa status tertinggi, jam kejadian, '
        'dan episode untuk setiap kabupaten/kota. Metode ini berbasis aturan, bukan machine learning, '
        'dan hasilnya adalah perkiraan intensitas pantulan radar, bukan pengukuran curah hujan di permukaan.</div>',
        unsafe_allow_html=True)

    st.write("")
    judul("Pertanyaan yang mungkin muncul")
    with st.expander("Kenapa tidak memakai clustering atau klasifikasi machine learning?"):
        st.write("Kelas intensitas sudah punya definisi baku (sedang, lebat, ekstrem) sehingga cukup dipisahkan "
                 "dengan ambang. Tidak ada data latih berlabel, dan tujuan analisisnya memetakan wilayah, bukan "
                 "membuat model prediksi. Pengembangan ke arah ML bisa dilakukan, misalnya memakai status ini "
                 "sebagai label untuk melatih model.")
    with st.expander("Kenapa ada penyaringan noise?"):
        st.write("Echo kuat yang hanya muncul sesaat atau terisolasi bisa berasal dari clutter atau artefak "
                 "gambar, bukan hujan. Karena itu piksel kuat harus konsisten antar citra atau membentuk "
                 "gumpalan. Yang tidak lolos dicatat sebagai ekstrem sesaat, bukan dihitung sebagai ekstrem.")
    with st.expander("Kenapa hasilnya disebut perkiraan?"):
        st.write("Nilai dBZ diambil dari warna gambar, bukan data mentah radar. Posisi piksel dihitung dari "
                 "kalibrasi lingkaran jarak, sehingga dekat batas kabupaten bisa meleset beberapa kilometer. "
                 "Reflektivitas juga bukan pengukuran hujan di permukaan.")
    with st.expander("Kenapa wilayah dekat radar terbaca kosong atau ringan?"):
        st.write("Area sekitar radar (sampai 15 km) dikosongkan karena ground clutter, sehingga kabupaten/kota "
                 "yang sebagian besar berada di zona itu bisa terbaca lebih rendah dari kenyataan.")
    with st.expander("Apa arti jam yang tertera pada peta dan tabel?"):
        st.write("Jam adalah rentang dari citra pertama sampai citra terakhir yang terdeteksi untuk status "
                 "tertinggi wilayah itu. Rentang ini bisa terputus-putus. Rincian tiap episode ada di tabel "
                 "episode pada tab Tabel dan Catatan.")

# ---- Ringkasan (alur cerita)
with tab0:
    judul("Ringkasan temuan",
          "Gambaran singkat kejadian dari citra radar, disusun otomatis dari hasil analisis.")
    rows = [x for x in D["ringkasan"] if x["wilayah"] != "Laut"]
    kw0 = {n: v for n, v in D["kronologi"]["wilayah"].items() if n != "Laut"}
    if not rows or not kw0:
        st.info("Tidak ada wilayah yang lolos kriteria pada periode ini.")
    else:
        interval = meta.get("interval_menit", 6)
        ek = [x for x in rows if x["status"] == "Ekstrem"]
        le = [x for x in rows if x["status"] == "Lebat"]
        se = [x for x in rows if x["status"] == "Sedang"]

        # jumlah wilayah per kelas pada tiap citra
        S = pd.DataFrame({n: v["status"] for n, v in kw0.items()}, index=waktu)
        pw = pd.DataFrame({"Sedang atau lebih": (S >= 1).sum(axis=1),
                           "Lebat atau lebih": (S >= 2).sum(axis=1),
                           "Ekstrem": (S >= 3).sum(axis=1)})
        t_p = pw["Lebat atau lebih"].idxmax()
        n_p = int(pw.loc[t_p, "Lebat atau lebih"])
        lama = sorted([x for x in rows if x.get("jumlah_citra_lebat")],
                      key=lambda x: -x["jumlah_citra_lebat"])[:5]
        luas = sorted([x for x in rows if x.get("luas_lebat_maks_km2")],
                      key=lambda x: -x["luas_lebat_maks_km2"])[:5]

        st.markdown(grid([
            ("Wilayah terdeteksi", len(rows)),
            ("Status tertinggi Ekstrem", len(ek)),
            ("Status tertinggi Lebat", len(le)),
            ("Status tertinggi Sedang", len(se)),
            ("Puncak sebaran lebat", f"{t_p} WIB"),
            ("Wilayah lebat atau lebih saat puncak", n_p)]), unsafe_allow_html=True)

        # alur waktu
        fig = go.Figure()
        for k, c in (("Sedang atau lebih", COL[1]), ("Lebat atau lebih", COL[2]), ("Ekstrem", COL[3])):
            fig.add_trace(go.Scatter(x=waktu, y=pw[k], mode="lines+markers", name=k,
                                     line=dict(color=c, width=3)))
        fig.update_layout(title="Jumlah kabupaten/kota per kelas pada tiap citra",
                          xaxis_title="Waktu (WIB)", yaxis_title="Jumlah wilayah",
                          height=380, margin=dict(t=50, b=10))
        tampil(fig, key="alur_waktu")

        # narasi otomatis
        nama_ek = ", ".join(x["wilayah"] for x in ek) or "tidak ada wilayah"
        p = [f"<b>Gambaran umum.</b> Pada {meta.get('hari', '')}, {meta.get('jam_awal', '')} sampai "
             f"{meta.get('jam_akhir', '')} WIB, radar mendeteksi echo hujan sedang atau lebih kuat di "
             f"{len(rows)} kabupaten/kota. Status tertingginya: {len(ek)} wilayah ekstrem, {len(le)} lebat, "
             f"dan {len(se)} sedang.",
             f"<b>Kapan.</b> Sebaran hujan lebat paling luas terjadi sekitar pukul {t_p} WIB, ketika "
             f"{n_p} kabupaten/kota berstatus lebat atau lebih."]
        if lama:
            x = lama[0]
            p.append(f"<b>Di mana.</b> Wilayah ekstrem: {nama_ek}. {x['wilayah']} paling lama berstatus lebat, "
                     f"terdeteksi di {x['jumlah_citra_lebat']} dari {len(waktu)} citra "
                     f"(sekitar {x['jumlah_citra_lebat'] * interval} menit)"
                     + (f", sedangkan area lebat terluas ada di {luas[0]['wilayah']} "
                        f"({luas[0]['luas_lebat_maks_km2']} km²)." if luas else "."))
        singkat = [x["wilayah"] for x in ek if x.get("jumlah_citra_ekstrem", 0) <= 2]
        if singkat:
            p.append(f"<b>Perlu dicermati.</b> Status ekstrem di {', '.join(singkat)} hanya terdeteksi di "
                     "satu atau dua citra, sehingga sebaiknya dikonfirmasi dengan data lain sebelum disimpulkan.")
        st.markdown('<div class="script">' + "<br><br>".join(p) + "</div>", unsafe_allow_html=True)

        # peringkat
        st.write("")
        ca, cb = st.columns(2)
        with ca:
            judul("Terlama berstatus lebat")
            st.dataframe(pd.DataFrame([{
                "Wilayah": x["wilayah"], "Jumlah citra": x["jumlah_citra_lebat"],
                "Perkiraan durasi (menit)": x["jumlah_citra_lebat"] * interval,
                "Rentang": jam(x, "lebat")} for x in lama]), hide_index=True)
        with cb:
            judul("Area lebat terluas")
            st.dataframe(pd.DataFrame([{
                "Wilayah": x["wilayah"], "Luas maks (km²)": x["luas_lebat_maks_km2"],
                "Rentang": jam(x, "lebat")} for x in luas]), hide_index=True)

        # kesimpulan
        st.write("")
        judul("Kesimpulan")
        st.markdown(
            '<div class="script">'
            f"Selama periode analisis, hujan lebat tersebar luas dengan puncak sekitar pukul {t_p} WIB, "
            f"melibatkan {n_p} kabupaten/kota sekaligus. Kelas ekstrem terbatas di {len(ek)} wilayah "
            "dan umumnya berlangsung singkat. Hasil ini menggambarkan intensitas pantulan radar yang "
            "diperkirakan dari citra, bukan pengukuran curah hujan di permukaan, sehingga paling tepat "
            "dipakai untuk melihat pola waktu dan sebaran, bukan angka hujan yang pasti."
            "</div>", unsafe_allow_html=True)
        # ---- tambahan tab Ringkasan: anomali dan sumber data
with tab0:
    b3 = meta.get("batas_ekstrem_dbz", 55)
    ses = [x for x in D["ringkasan"] if x["wilayah"] != "Laut" and x.get("ekstrem_sesaat")]

    st.write("")
    judul("Anomali: echo ekstrem sesaat",
          f"Echo ≥{b3} dBZ yang tidak lolos penyaringan noise, sehingga belum terkonfirmasi sebagai ekstrem.")
    if ses:
        st.dataframe(pd.DataFrame([{
            "Wilayah": x["wilayah"],
            "Status tertinggi": x["status"],
            "Jam echo sesaat": x["ekstrem_sesaat"],
            "Jarak radar (km)": x["jarak_radar_km"]} for x in ses]), hide_index=True)
        st.caption(f"{len(ses)} kabupaten/kota. Perlu dikonfirmasi dengan data lain "
                   "sebelum disimpulkan sebagai kejadian ekstrem.")
    else:
        st.info("Tidak ada echo ekstrem sesaat pada periode ini.")

    st.write("")
    judul("Sumber data")
    st.markdown(
        '<div class="script">Citra radar cuaca: BMKG Stasiun Meteorologi Juanda '
        f'(citra PPI, {meta.get("hari", "")}). Batas kabupaten/kota: GADM level 2. '
        'Nilai dBZ dibaca dari warna gambar sehingga hanya perkiraan, dan hasilnya adalah '
        'intensitas pantulan radar, bukan pengukuran curah hujan di permukaan.</div>',
        unsafe_allow_html=True)