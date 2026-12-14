# Karma trend sinyal paneli
# Her ay başında çalıştır:  python sinyal_paneli.py
# - 102 BIST hissesinin güncel fiyatlarını Yahoo'dan çeker
# - Karma puanı hesaplar (12 ay momentum + 52 hafta zirvesine yakınlık + 50/200 gün ortalama farkı)
# - Elindeki hisselere göre AL / SAT / TUT sinyali üretir, sinyal.html dosyasını tarayıcıda açar
# - Önerilen portföyü portfoy.json'a kaydeder (farklı alım yaptıysan bu dosyayı düzelt)

import json, os, sys, webbrowser
from datetime import date
import pandas as pd
import numpy as np

N, TAMPON, SEKTOR_SINIR = 6, 3, 2
SEKTOR = {
    "AEFES": "Gıda", "CCOLA": "Gıda", "ULKER": "Gıda", "TABGD": "Gıda", "TUKAS": "Gıda", "OBAMS": "Gıda",
    "BIMAS": "Perakende", "MGROS": "Perakende", "SOKM": "Perakende", "MAVI": "Perakende",
    "FROTO": "Otomotiv", "TOASO": "Otomotiv", "DOAS": "Otomotiv", "KARSN": "Otomotiv", "OTKAR": "Otomotiv",
    "TTRAK": "Otomotiv", "KATMR": "Otomotiv", "EGEEN": "Otomotiv",
    "ARCLK": "Dayanıklı", "VESTL": "Dayanıklı",
    "EREGL": "Metal", "KRDMD": "Metal", "ISDMR": "Metal", "BRSAN": "Metal", "KCAER": "Metal",
    "TRALT": "Madencilik", "TRMET": "Madencilik", "CVKMD": "Madencilik",
    "TUPRS": "Kimya", "PETKM": "Kimya", "SASA": "Kimya", "AKSA": "Kimya", "KORDS": "Kimya", "HEKTS": "Kimya",
    "GUBRF": "Kimya", "EGGUB": "Kimya",
    "AKSEN": "Enerji", "AKFYE": "Enerji", "CANTE": "Enerji", "CWENE": "Enerji", "ENERY": "Enerji", "ENJSA": "Enerji",
    "ENTRA": "Enerji", "GWIND": "Enerji", "ODAS": "Enerji", "ZOREN": "Enerji", "IZENR": "Enerji", "AHGAZ": "Enerji",
    "TRENJ": "Enerji", "AYGAZ": "Enerji",
    "AKCNS": "İnşaat", "BTCIM": "İnşaat", "CIMSA": "İnşaat", "LMKDC": "İnşaat", "OYAKC": "İnşaat", "QUAGR": "İnşaat",
    "ENKAI": "İnşaat", "GLRMK": "İnşaat", "EUREN": "İnşaat",
    "THYAO": "Ulaşım", "PGSUS": "Ulaşım", "TAVHL": "Ulaşım", "PASEU": "Ulaşım", "RYSAS": "Ulaşım", "GRSEL": "Ulaşım",
    "TCELL": "Telekom", "TTKOM": "Telekom",
    "ASELS": "Sanayi", "ALTNY": "Sanayi", "ASTOR": "Sanayi", "SISE": "Sanayi", "TCKRC": "Sanayi",
    "MPARK": "Sağlık",
    "AKBNK": "Banka", "ALBRK": "Banka", "GARAN": "Banka", "HALKB": "Banka", "ISCTR": "Banka", "TSKB": "Banka",
    "VAKBN": "Banka", "YKBNK": "Banka",
    "ANHYT": "Finans", "ANSGR": "Finans", "TURSG": "Finans", "ISMEN": "Finans",
    "KCHOL": "Holding", "SAHOL": "Holding", "ALARK": "Holding", "AGHOL": "Holding", "DOHOL": "Holding",
    "GLYHO": "Holding", "PAHOL": "Holding", "BERA": "Holding", "ECZYT": "Holding", "BRYAT": "Holding",
    "TKFEN": "Holding", "ECILC": "Holding",
    "EKGYO": "GYO", "RGYAS": "GYO", "SNGYO": "GYO", "TRGYO": "GYO", "FENER": "Spor",
}
PORTFOY = "portfoy.json"


def fiyatlari_cek():
    import yfinance as yf
    kodlar = [k + ".IS" for k in SEKTOR] + ["XU100.IS"]
    print("Fiyatlar çekiliyor...")
    df = yf.download(kodlar, period="2y", progress=False, auto_adjust=False, group_by="column")
    close, adj = df["Close"].copy(), df["Adj Close"].copy()
    close.columns = [c.replace(".IS", "") for c in close.columns]
    adj.columns = [c.replace(".IS", "") for c in adj.columns]
    return close, adj


def bolunme_duzelt(close, adj):
    for k in adj.columns:
        c, t = close[k].copy(), adj[k].copy()
        r = c.pct_change()
        for x in r[(r < -0.3) | (r > 0.3)].index:
            f = c[x] / c.shift(1)[x]
            c[c.index < x] *= f
            t[t.index < x] *= f
        adj[k] = t
    return adj


def karma_puan(TR):
    TR = TR.ffill()
    ma200 = TR.rolling(200, min_periods=150).mean().iloc[-1]
    ma50 = TR.rolling(50, min_periods=40).mean().iloc[-1]
    hi = TR.rolling(252, min_periods=200).max().iloc[-1]
    son = TR.iloc[-1]
    mom = TR.iloc[-22] / TR.iloc[-253] - 1 if len(TR) > 253 else pd.Series(dtype=float)
    t = pd.DataFrame({"momentum": mom, "zirve": son / hi - 1, "kesisim": ma50 / ma200 - 1}).dropna()
    t["sira_ort"] = t[["momentum", "zirve", "kesisim"]].rank(ascending=False).mean(axis=1)
    return t.sort_values("sira_ort")


def secim(tablo, eldeki):
    sira = {k: i for i, k in enumerate(tablo.index)}
    tut = [k for k in eldeki if k in sira and sira[k] < N + TAMPON]
    yeni = list(tut)
    for k in tablo.index:
        if len(yeni) >= N:
            break
        if k in yeni or sum(SEKTOR[x] == SEKTOR[k] for x in yeni) >= SEKTOR_SINIR:
            continue
        yeni.append(k)
    return yeni


def html_yaz(tablo, yeni, eldeki, xu, tarih):
    al = [k for k in yeni if k not in eldeki]
    sat = [k for k in eldeki if k not in yeni]
    tut = [k for k in yeni if k in eldeki]
    sira = {k: i + 1 for i, k in enumerate(tablo.index)}

    def bar(oran, renk):
        oran = max(0.0, min(1.0, oran))
        return f'<div class="bar"><div style="width:{oran*100:.0f}%;background:{renk}"></div></div>'

    def olcu(r):
        m = r.momentum; z = r.zirve; g = r.kesisim
        yz = lambda v: ("-" if v < -0.005 else "") + f"%{abs(v)*100:.0f}"
        return [("12 ay getiri", yz(m), m / 1.5),
                ("Zirveye uzaklık", yz(z), 1 + z / 0.4),
                ("50/200 farkı", yz(g), g / 0.4)]

    def kart(k, tur):
        renk = {"AL": "#16a34a", "SAT": "#dc2626", "TUT": "#64748b"}[tur]
        r = tablo.loc[k] if k in tablo.index else None
        satirlar = ""
        if r is not None:
            for ad, deger, oran in olcu(r):
                satirlar += f'<div class="olcu"><span>{ad}</span><b>{deger}</b></div>{bar(oran, renk)}'
        else:
            satirlar = '<div class="olcu"><span>Sıralamada yok</span></div>'
        rk = f"#{sira[k]}" if k in sira else "–"
        return (f'<div class="kart"><div class="ust"><span class="rozet" style="background:{renk}">{tur}</span>'
                f'<span class="sira">{rk}</span></div><div class="kod">{k}</div>'
                f'<div class="sek">{SEKTOR.get(k, "")}</div>{satirlar}</div>')

    kartlar = "".join([kart(k, "AL") for k in al] + [kart(k, "SAT") for k in sat] + [kart(k, "TUT") for k in tut])
    liste = ""
    for i, (k, r) in enumerate(tablo.head(15).iterrows()):
        sec = k in yeni
        hucre = "".join(f'<div class="hucre"><span>{deger}</span>{bar(oran, "#2563eb")}</div>' for _, deger, oran in olcu(r))
        liste += (f'<div class="satir{" sec" if sec else ""}"><div class="no">{i+1}</div>'
                  f'<div class="ad"><b>{k}</b><small>{SEKTOR[k]}</small></div>{hucre}'
                  f'<div class="durum">{"Portföyde" if sec else ""}</div></div>')
    yukari = xu[0] > xu[1]
    piyasa_renk = "#16a34a" if yukari else "#dc2626"
    piyasa = "Piyasa yükseliş trendinde" if yukari else "Piyasa düşüş trendinde"
    piyasa_alt = (f"BIST100 {xu[0]:,.0f} · 200 günlük ort. {xu[1]:,.0f}").replace(",", ".")
    return f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sinyal paneli {tarih}</title><style>
:root{{--bg:#f4f6fa;--kart:#fff;--yazi:#0f172a;--soluk:#64748b;--cizgi:#e2e8f0}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0b1220;--kart:#131c2e;--yazi:#e5e7eb;--soluk:#94a3b8;--cizgi:#1f2a40}}}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--yazi);font-family:"Segoe UI",system-ui,Arial,sans-serif}}
.sayfa{{max-width:1000px;margin:0 auto;padding:28px 18px 40px}}
.bas{{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:12px;margin-bottom:20px}}
h1{{margin:0;font-size:26px;letter-spacing:-.5px}} .alt{{color:var(--soluk);font-size:14px;margin-top:4px}}
.piyasa{{display:flex;align-items:center;gap:10px;background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;padding:10px 14px}}
.nokta{{width:10px;height:10px;border-radius:50%}} .piyasa b{{display:block;font-size:14px}} .piyasa small{{color:var(--soluk)}}
.ozet{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:24px}}
.tile{{background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;padding:14px 16px}}
.tile small{{color:var(--soluk);font-size:13px}} .tile div{{font-size:30px;font-weight:700;margin-top:2px}}
h2{{font-size:16px;margin:26px 0 12px;color:var(--soluk);text-transform:uppercase;letter-spacing:.6px}}
.kartlar{{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}}
.kart{{background:var(--kart);border:1px solid var(--cizgi);border-radius:14px;padding:16px 18px}}
.ust{{display:flex;justify-content:space-between;align-items:center}}
.rozet{{color:#fff;font-weight:700;font-size:12px;padding:3px 10px;border-radius:999px;letter-spacing:.5px}}
.sira{{color:var(--soluk);font-weight:600}} .kod{{font-size:28px;font-weight:800;margin-top:10px;letter-spacing:-.5px}}
.sek{{color:var(--soluk);font-size:13px;margin-bottom:12px}}
.olcu{{display:flex;justify-content:space-between;font-size:13px;color:var(--soluk);margin-top:8px}} .olcu b{{color:var(--yazi)}}
.bar{{height:6px;background:var(--cizgi);border-radius:999px;overflow:hidden;margin-top:4px}} .bar div{{height:100%;border-radius:999px}}
.liste{{background:var(--kart);border:1px solid var(--cizgi);border-radius:14px;overflow:hidden}}
.satir{{display:grid;grid-template-columns:36px 1.3fr 1fr 1fr 1fr 80px;gap:14px;align-items:center;padding:10px 16px;border-top:1px solid var(--cizgi)}}
.satir:first-child{{border-top:none}} .sec{{background:rgba(22,163,74,.08)}}
.no{{width:28px;height:28px;border-radius:50%;background:var(--cizgi);display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700}}
.ad b{{display:block}} .ad small{{color:var(--soluk)}} .hucre span{{font-size:13px}}
.durum{{font-size:12px;color:#16a34a;font-weight:700;text-align:right}}
.basliklar{{display:grid;grid-template-columns:36px 1.3fr 1fr 1fr 1fr 80px;gap:14px;padding:0 16px 6px;font-size:12px;color:var(--soluk)}}
.not{{margin-top:22px;font-size:12px;color:var(--soluk);line-height:1.6}}
@media (max-width:640px){{.satir,.basliklar{{grid-template-columns:30px 1fr 1fr}} .satir .hucre:nth-child(n+4),.satir .durum,.basliklar span:nth-child(n+4){{display:none}}}}
</style></head><body><div class="sayfa">
<div class="bas"><div><h1>Sinyal paneli</h1><div class="alt">{tarih} · Karma trend · 6 hisse eşit ağırlık · sektör başına en fazla 2</div></div>
<div class="piyasa"><span class="nokta" style="background:{piyasa_renk}"></span><div><b>{piyasa}</b><small>{piyasa_alt}</small></div></div></div>
<div class="ozet"><div class="tile"><small>Al</small><div style="color:#16a34a">{len(al)}</div></div>
<div class="tile"><small>Sat</small><div style="color:#dc2626">{len(sat)}</div></div>
<div class="tile"><small>Tut</small><div>{len(tut)}</div></div></div>
<h2>Bu ayın sinyalleri</h2><div class="kartlar">{kartlar}</div>
<h2>Karma sıralama · ilk 15</h2>
<div class="basliklar"><span></span><span>Hisse</span><span>12 ay getiri</span><span>Zirveye uzaklık</span><span>50/200 farkı</span><span></span></div>
<div class="liste">{liste}</div>
<div class="not">Kural: karma sıralamada ilk 6'yı al; elindeki hisseyi ancak ilk 9'un dışına düşerse sat. Ayda bir çalıştır.
Geçmiş testler bu kuralın BIST100'ü ve hisse ortalamasını geçtiğini gösterdi ama gelecek için garanti değildir; yatırım tavsiyesi değildir.</div>
</div></body></html>"""


def main():
    close, adj = fiyatlari_cek()
    xu = adj.pop("XU100")
    close = close.drop(columns=["XU100"], errors="ignore")
    TR = bolunme_duzelt(close, adj).dropna(how="all", axis=1)
    tablo = karma_puan(TR)
    eldeki = json.load(open(PORTFOY, encoding="utf-8")) if os.path.exists(PORTFOY) else []
    yeni = secim(tablo, eldeki)
    xu = xu.dropna()
    xu_durum = (xu.iloc[-1], xu.rolling(200).mean().iloc[-1])
    tarih = TR.dropna(how="all").index[-1].strftime("%d.%m.%Y")
    os.makedirs("docs", exist_ok=True)
    with open("docs/index.html", "w", encoding="utf-8") as f:
        f.write(html_yaz(tablo, yeni, eldeki, xu_durum, tarih))
    json.dump(yeni, open(PORTFOY, "w", encoding="utf-8"), ensure_ascii=False)
    print("AL:", [k for k in yeni if k not in eldeki], " SAT:", [k for k in eldeki if k not in yeni])


if __name__ == "__main__":
    main()
