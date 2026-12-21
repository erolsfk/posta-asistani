"""Posta asistanı veri deposu.

Tüm ajanlar ve pano, data/durum.json dosyasına yalnızca bu modül üzerinden yazar.
Kullanım:
  python tools/veri.py ozet
  python tools/veri.py gruplar
  python tools/veri.py grup-goster <grup>
  python tools/veri.py uygula <analiz.json> [--kaynak zamanlanmis|panel|elle]
  python tools/veri.py plan-kaydet <grup> <plan.json>
  python tools/veri.py cevap-kaydet <grup> <cevaplar.json>
  python tools/veri.py taslak-kaydet <grup> <taslak.json>
  python tools/veri.py okuma-ayari [--gun N]          # arama ayarları; --gun verilirse ayardaki gün sayısı yerine N gün
  python tools/veri.py yeni-ayikla <gelen.json> [--hepsi]  # bilinenlerin okundu bilgisini günceller, yenileri analiz girdisine yazar
  python tools/veri.py gelen-kaydet <ham.json> [--beklenen N]   # Outlook sonuçlarını data/gelen/<tarih>.json'a yazar; N tutmazsa kaydetmez
  python tools/veri.py uygula-bekleyen [kaynak]        # bugünün analizi panoya işlenmemişse işler (sabah betiği)
  python tools/veri.py taslak-baglanti-kaydet <grup> <bağlantı>...   # Outlook taslak bağlantılarını kaydeder
  python tools/veri.py mail-bul <aranan metin>         # gönderen/konu/özette arar (tekil cevap için)
  python tools/veri.py tekil-grup <mail-id>             # tek bir e-postaya cevap için tek kişilik grup açar
  python tools/veri.py gonderim-paketi <grup> [--hedef tum|kalan|deneme]   # konu, HTML metin, 49'arlı BCC parçaları
  python tools/veri.py gonderildi-kaydet <grup> <adet> <kanal> [eksik] [--hedef H] [--parcalar 1,2]
"""
import contextlib
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(KOK, "data")
DURUM = os.path.join(DATA, "durum.json")
KILIT = DURUM + ".lock"
KATEGORILER = ("akademik", "ogrenci", "idari", "toplanti", "takip", "diger")
KARARLAR = ("gonderildi", "degerlendirmede", "kucuk_revizyon", "buyuk_revizyon", "kabul", "red", "hakem_daveti", "diger")
TURLER = ("makale", "bildiri", "proje", "hakemlik", "diger")
ONCELIK = ("yuksek", "orta", "dusuk")
BOS = {"mails": {}, "groups": {}, "actions": {}, "reports": {}, "akademik": {}, "toplantilar": {}}

for akis in (sys.stdout, sys.stderr):  # Windows konsolunda Türkçe karakterler
    with contextlib.suppress(Exception):
        akis.reconfigure(encoding="utf-8")


def bugun():
    return dt.date.today().isoformat()


def simdi_ms():
    return int(time.time() * 1000)


def kisa_id(s):
    return hashlib.sha1(str(s).encode("utf-8")).hexdigest()[:12]


_TR = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosucgiosuaiu")


def anahtar(s):
    s = str(s or "").translate(_TR).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60]
    return s or kisa_id(s)


def kat(c):
    return c if c in KATEGORILER else "diger"


def ayarlar():
    yol = os.path.join(KOK, "config.json")
    try:
        with open(yol, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


@contextlib.contextmanager
def kilit():
    os.makedirs(DATA, exist_ok=True)
    for _ in range(100):
        try:
            fd = os.open(KILIT, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except FileExistsError:
            with contextlib.suppress(OSError):
                if time.time() - os.path.getmtime(KILIT) > 30:
                    os.remove(KILIT)
                    continue
            time.sleep(0.1)
    else:
        raise RuntimeError("durum.json kilidi alınamadı")
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            os.remove(KILIT)


def oku():
    try:
        with open(DURUM, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    for k, v in BOS.items():
        d.setdefault(k, dict(v))
    return d


def yaz(d):
    os.makedirs(DATA, exist_ok=True)
    gecici = DURUM + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(gecici, DURUM)


@contextlib.contextmanager
def degistir():
    with kilit():
        d = oku()
        yield d
        yaz(d)


def json_oku(yol):
    with open(yol, encoding="utf-8-sig") as f:
        metin = f.read().strip()
    if metin.startswith("```"):
        metin = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", metin)
    return json.loads(metin)


# ---------- işlemler ----------

GIRDI = os.path.join(DATA, "is", "analiz-girdi.json")
GIRDI_MOD = os.path.join(DATA, "is", "analiz-girdi-mod.json")


def yeni_ayikla(yol, hepsi=False):
    """Toplayıcının dosyasını ikiye ayırır: daha önce analiz edilmiş e-postaların yalnızca okundu bilgisi
    güncellenir; analize yalnızca yeni e-postalar gider (data/is/analiz-girdi.json). `hepsi` ile hepsi gider."""
    liste = json_oku(yol)
    if not isinstance(liste, list):
        raise SystemExit("Toplayıcı dosyası e-posta listesi değil.")
    yeni, bilinen, guncel = [], 0, 0
    with degistir() as d:
        for m in liste:
            if not isinstance(m, dict) or not m.get("id"):
                continue
            kayit = d["mails"].get("m-" + kisa_id(m["id"]))
            if kayit and not hepsi:
                bilinen += 1
                if isinstance(m.get("okundu"), bool) and kayit.get("okundu") != m["okundu"]:
                    kayit["okundu"] = m["okundu"]
                    guncel += 1
            else:
                yeni.append(m)
    with open(GIRDI, "w", encoding="utf-8") as f:
        json.dump(yeni, f, ensure_ascii=False, indent=1)
    with open(GIRDI_MOD, "w", encoding="utf-8") as f:
        json.dump({"mod": "hepsi" if hepsi else "yeni", "at": simdi_ms(), "ids": [str(m["id"]) for m in yeni]}, f)
    return {"yeni": len(yeni), "bilinen": bilinen, "okundu_guncellenen": guncel,
            "dosya": os.path.relpath(GIRDI, KOK).replace(os.sep, "/")}


def _girdi_modu():
    """Son yeni-ayikla çağrısının bilgisi (3 saatten eskiyse ya da işlendiyse yok sayılır)."""
    with contextlib.suppress(OSError, ValueError):
        g = json.load(open(GIRDI_MOD, encoding="utf-8"))
        if not g.get("islendi") and simdi_ms() - int(g.get("at") or 0) < 3 * 3600 * 1000:
            return g
    return None


def uygula(analiz, kaynak="elle"):
    mails = analiz.get("mails") or []
    groups = analiz.get("groups") or []
    actions = analiz.get("actions") or []
    r = analiz.get("report") or {}
    yeni_g = gunc_g = yeni_a = 0
    okundu = {}  # toplayıcının kaydettiği okundu bilgisi, kaynak kimliğe göre
    for yol in sorted(glob.glob(os.path.join(DATA, "gelen", "*.json")))[-7:]:
        with contextlib.suppress(OSError, ValueError):
            for x in json.load(open(yol, encoding="utf-8")):
                if isinstance(x, dict) and x.get("id") and isinstance(x.get("okundu"), bool):
                    okundu[str(x["id"])] = x["okundu"]
    with degistir() as d:
        for g in groups:
            gid = "g-" + anahtar(g.get("key") or g.get("title"))
            cur = d["groups"].get(gid)
            gor = {}
            for s in (cur or {}).get("senders", []) + (g.get("senders") or []):
                k = str(s.get("email") or s.get("name") or "").lower().strip()
                if k and k not in gor:
                    gor[k] = {"name": str(s.get("name") or ""), "email": str(s.get("email") or "")}
            senders = list(gor.values())
            buyudu = cur is not None and len(senders) > len(cur.get("senders", []))
            ornek = list(dict.fromkeys((cur or {}).get("samples", []) + [str(x) for x in g.get("samples") or []]))[:8]
            yeni = dict(cur or {})
            yeni.update({
                "id": gid,
                "title": (cur or {}).get("title") or str(g.get("title") or ""),
                "category": kat(g.get("category") or (cur or {}).get("category")),
                "question": (cur or {}).get("question") or str(g.get("question") or ""),
                "count": max(len(senders), int(g.get("count") or 0), int((cur or {}).get("count") or 0)),
                "senders": senders,
                "samples": ornek,
                "status": "open" if cur is None else ("open" if cur.get("status") == "answered" and buyudu else cur.get("status", "open")),
                "updated": simdi_ms(),
            })
            d["groups"][gid] = yeni
            if cur is None:
                yeni_g += 1
            elif buyudu:
                gunc_g += 1
        for m in mails:
            mid = "m-" + kisa_id(m.get("id") or f'{m.get("from")}|{m.get("subject")}|{m.get("date")}')
            link = str(m.get("link") or "")
            eski = d["mails"].get(mid) or {}
            d["mails"][mid] = {
                "id": mid, "kaynak_id": str(m.get("id") or eski.get("kaynak_id") or ""), "date": str(m.get("date") or ""), "from": str(m.get("from") or ""),
                "name": str(m.get("name") or ""), "subject": str(m.get("subject") or ""),
                "summary": str(m.get("summary") or ""), "category": kat(m.get("category")),
                "group": ("g-" + anahtar(m["group"])) if m.get("group") else "",
                "needsReply": bool(m.get("needsReply")), "link": link if link.startswith("https://") else "",
                "okundu": okundu.get(str(m.get("id") or ""), eski.get("okundu")),
            }
        acik = {a["title"].strip().lower() for a in d["actions"].values() if a.get("status") != "done"}
        for a in actions:
            baslik = str(a.get("title") or "").strip()
            if not baslik or baslik.lower() in acik:
                continue
            aid = "a-" + kisa_id(baslik.lower())
            if aid in d["actions"] or _ayni_is_var(d, a):
                continue
            due = str(a.get("due") or "")
            d["actions"][aid] = {
                "id": aid, "title": baslik, "detail": str(a.get("detail") or ""),
                "grup": ("g-" + anahtar(a["grup"])) if a.get("grup") else "",
                "mail": ("m-" + kisa_id(a["mail"])) if a.get("mail") else "",
                "due": due if re.fullmatch(r"\d{4}-\d{2}-\d{2}", due) else "",
                "priority": a.get("priority") if a.get("priority") in ONCELIK else "orta",
                "category": kat(a.get("category")), "status": "open",
                "source": str(a.get("source") or ""), "created": simdi_ms(),
            }
            acik.add(baslik.lower())
            yeni_a += 1
        gm = _girdi_modu()
        if gm:
            # analizin atladığı e-postalar: iki denemeden sonra sade bir kayıtla panoya alınır (sonsuz tekrar olmasın)
            ham = {}
            with contextlib.suppress(OSError, ValueError):
                ham = {str(x.get("id")): x for x in json.load(open(GIRDI, encoding="utf-8")) if isinstance(x, dict)}
            deneme = d.setdefault("analiz_deneme", {})
            for kid in gm.get("ids", []):
                mid = "m-" + kisa_id(kid)
                if mid in d["mails"]:
                    deneme.pop(kid, None)
                    continue
                deneme[kid] = deneme.get(kid, 0) + 1
                x = ham.get(kid)
                if x and deneme[kid] >= 2:
                    d["mails"][mid] = {"id": mid, "kaynak_id": kid, "from": x.get("from", ""), "name": x.get("name", ""),
                                       "subject": x.get("subject", ""), "date": x.get("date", ""),
                                       "summary": str(x.get("summary") or "")[:300], "category": "diger",
                                       "needsReply": False, "link": x.get("link", ""), "okundu": x.get("okundu")}
                    deneme.pop(kid, None)
        ak_n = akademik_isle(d, analiz.get("akademik") or [])
        tp_n = toplanti_isle(d, analiz.get("toplantilar") or [])
        tekillestir(d)
        kayitlari_temizle(d)
        onceki = d["reports"].get(bugun())
        if (r or mails) and onceki and gm and gm.get("mod") == "yeni":
            # gün içindeki ikinci, üçüncü yenileme: yalnızca yeni e-postalar analiz edildi, sabahki raporun üstüne eklenir
            yeni_hl = [str(x) for x in (r.get("highlights") or [])]
            onceki.update({
                "headline": str(r.get("headline") or onceki.get("headline") or ""),
                "highlights": list(dict.fromkeys(yeni_hl + onceki.get("highlights", [])))[:6],
                "plan": [{"text": str(p.get("text") if isinstance(p, dict) else p or "")} for p in (r.get("plan") or [])][:8] or onceki.get("plan", []),
                "counts": {k: int(onceki.get("counts", {}).get(k, 0)) + int((r.get("counts") or {}).get(k) or 0) for k in KATEGORILER},
                "total": int(onceki.get("total") or 0) + int(r.get("total") or len(mails)), "by": kaynak, "created": simdi_ms(),
            })
        elif r or mails:
            d["reports"][bugun()] = {
                "date": bugun(), "by": kaynak, "headline": str(r.get("headline") or ""),
                "highlights": [str(x) for x in (r.get("highlights") or [])][:6],
                "plan": [{"text": str(p.get("text") if isinstance(p, dict) else p or "")} for p in (r.get("plan") or [])][:8],
                "counts": {k: int((r.get("counts") or {}).get(k) or 0) for k in KATEGORILER},
                "total": int(r.get("total") or len(mails)), "created": simdi_ms(),
            }
        if gm:
            gm["islendi"] = True
            with contextlib.suppress(OSError):
                with open(GIRDI_MOD, "w", encoding="utf-8") as f:
                    json.dump(gm, f)
        # en fazla 1500 e-posta ve 60 rapor tut
        if len(d["mails"]) > 1500:
            for k in sorted(d["mails"], key=lambda k: d["mails"][k].get("date", ""))[:-1500]:
                del d["mails"][k]
        for k in sorted(d["reports"])[:-60]:
            del d["reports"][k]
    return (f"{len(mails)} e-posta işlendi; {yeni_g} yeni, {gunc_g} büyüyen soru grubu; {yeni_a} yeni aksiyon; "
            f"{ak_n} akademik güncelleme; {tp_n} toplantı güncellemesi.")


def _tarih(x):
    x = str(x or "")
    return x if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x) else ""


def _saat(x):
    x = str(x or "")
    return x if re.fullmatch(r"\d{2}:\d{2}", x) else ""


def _no_konuda(no, m):
    return bool(no) and no.lower() in str(m.get("subject", "")).lower()


def _dogru_mail(d, no, mid, kullanilan=()):
    """Gönderi numarası verilen e-postanın konusunda yoksa, konusunda bu numara geçen e-postayı bulur."""
    m = d["mails"].get(mid)
    if not no or (m and _no_konuda(no, m)):
        return mid
    adaylar = [x for x in d["mails"].values() if _no_konuda(no, x) and x["id"] not in kullanilan]
    return adaylar[0]["id"] if len(adaylar) == 1 else mid


def akademik_isle(d, liste):
    """Dergi/konferans/proje geri dönüşlerini gönderi numarasına (yoksa başlığa) göre tek kartta birleştirir."""
    n = 0
    for x in liste:
        if not isinstance(x, dict):
            continue
        anah = anahtar(x.get("gonderi_no") or x.get("key") or x.get("baslik"))
        if not anah:
            continue
        kid = "ak-" + anah
        cur = d["akademik"].get(kid) or {"id": kid, "gecmis": [], "yapilacaklar": [], "durum": "acik", "created": simdi_ms()}
        mid = ("m-" + kisa_id(x["mail"])) if x.get("mail") else ""
        no = str(x.get("gonderi_no") or cur.get("gonderi_no") or "").strip()
        dm = _dogru_mail(d, no, mid, {g.get("mail") for g in cur["gecmis"]})
        if dm != mid:
            mid = dm
            x = {**x, "date": d["mails"][dm].get("date", x.get("date"))}
        tarih = str(x.get("date") or "")
        karar = x.get("karar") if x.get("karar") in KARARLAR else "diger"
        if not any(g.get("mail") == mid and mid for g in cur["gecmis"]):
            cur["gecmis"].append({"date": tarih, "karar": karar, "ozet": str(x.get("ozet") or "")[:400], "mail": mid})
            cur["gecmis"].sort(key=lambda g: g.get("date", ""))
        son = cur["gecmis"][-1]
        if (son["karar"] in ("gonderildi", "degerlendirmede") and cur.get("karar") in ("kucuk_revizyon", "buyuk_revizyon")
                and son.get("mail") == mid):
            for y in cur["yapilacaklar"]:
                if not y["done"]:
                    y.update(done=True, otomatik=True)
            cur["_rev_kapandi"] = mid
            if not _tarih(x.get("son_tarih")):
                cur["son_tarih"] = ""
        cur["karar"] = son["karar"]
        cur["son_mail"] = son.get("mail", "")
        cur["son_guncelleme"] = son.get("date", "")
        for alan in ("gonderi_no", "baslik", "mecra"):
            if x.get(alan) and (not cur.get(alan) or tarih >= cur.get("_alan_tarih", "")):
                cur[alan] = str(x[alan])[:300]
        cur["_alan_tarih"] = max(tarih, cur.get("_alan_tarih", ""))
        cur["tur"] = x.get("tur") if x.get("tur") in TURLER else cur.get("tur", "diger")
        if _tarih(x.get("son_tarih")) and tarih >= cur.get("_son_tarih_kaynak", ""):
            cur["son_tarih"] = _tarih(x["son_tarih"])
            cur["_son_tarih_kaynak"] = tarih
        var = {y["text"].strip().lower() for y in cur["yapilacaklar"]}
        for t in x.get("yapilacaklar") or []:
            t = str(t).strip()[:300]
            if t and t.lower() not in var:
                cur["yapilacaklar"].append({"id": "y-" + kisa_id(kid + t.lower()), "text": t, "done": False})
                var.add(t.lower())
        if karar in ("kabul", "red") and cur.get("durum") == "acik" and not any(not y["done"] for y in cur["yapilacaklar"]):
            cur["durum"] = "sonuclandi"
        elif karar not in ("kabul", "red") and cur.get("durum") == "sonuclandi":
            cur["durum"] = "acik"
        cur["updated"] = simdi_ms()
        if mid and mid in d["mails"]:
            d["mails"][mid]["category"] = "akademik"
            d["mails"][mid]["akademik"] = kid
        d["akademik"][kid] = cur
        n += 1
    return n


_DUR = {"ve", "ile", "icin", "için", "bir", "bu", "the", "and", "for", "of", "to", "a", "in", "on", "-", "hk", "hk."}


def _kokler(metin):
    t = str(metin or "").lower().translate(str.maketrans("ıİçğöşü", "iicgosu"))
    return {w[:3] for w in re.findall(r"[a-z0-9]+", t) if len(w) > 1 and w not in _DUR}


def _benzer(a, b, esik=0.3):
    x, y = _kokler(a), _kokler(b)
    return bool(x and y) and len(x & y) / len(x | y) >= esik


def _kisi(a):
    t = str(a.get("source") or "").split("/")[0].lower().translate(str.maketrans("ıİçğöşü", "iicgosu"))
    w = re.findall(r"[a-z0-9]+", t)
    return w[0][:3] if w else ""


def _ayni_is(a, b):
    """İki aksiyon aynı iş mi: aynı e-postadan (ya da aynı kişiden), aynı son tarihle, benzer cümleyle."""
    if a.get("mail") and b.get("mail"):
        kaynak = a["mail"] == b["mail"]
    else:
        kaynak = bool(_kisi(a)) and _kisi(a) == _kisi(b)
    if not kaynak:
        return False
    if (a.get("due") or "") and (b.get("due") or "") and a["due"] != b["due"]:
        return _benzer(a.get("title"), b.get("title"), 0.5)
    return _benzer(a.get("title"), b.get("title"))


def _ayni_is_var(d, yeni):
    y = {"title": yeni.get("title"), "source": yeni.get("source"), "due": str(yeni.get("due") or ""),
         "mail": ("m-" + kisa_id(yeni["mail"])) if yeni.get("mail") else ""}
    return any(_ayni_is(y, a) for a in d["actions"].values())


def _akademik_tahmin(m):
    """Analizin atladığı akademik e-posta için konudan basit bir kart çıkarır."""
    metin = f'{m.get("subject", "")} {m.get("summary", "")}'
    k = metin.lower()
    karar = ("kabul" if re.search(r"accept|kabul edil", k) else "red" if re.search(r"reject|desteklenme|reddedil", k)
             else "buyuk_revizyon" if "major revision" in k else "kucuk_revizyon" if "minor revision" in k
             else "hakem_daveti" if re.search(r"invitation to review|hakemlik", k)
             else "degerlendirmede" if re.search(r"under review|received|değerlendirme", k) else "diger")
    no = re.search(r"\b[A-Z]{2,}[A-Z0-9]*-[A-Z0-9-]*\d{2,}\b|#\d+", m.get("subject", "") + " " + m.get("summary", ""))
    baslik = re.search(r'["“]([^"”]{8,200})["”]', metin)
    on_ek = re.match(r"\[([^\]]+)\]", m.get("subject", ""))
    return {"gonderi_no": (on_ek.group(1) + " " if on_ek and no and no.group(0).startswith("#") else "") + (no.group(0) if no else ""),
            "baslik": baslik.group(1) if baslik else m.get("subject", ""), "mecra": on_ek.group(1) if on_ek else "",
            "tur": "hakemlik" if karar == "hakem_daveti" else "diger", "karar": karar, "yapilacaklar": [],
            "ozet": "Konudan çıkarıldı; ayrıntı için e-postayı açın.", "mail": m.get("kaynak_id") or "", "date": m.get("date", "")}


def kayitlari_temizle(d):
    """Yinelenen aksiyonları ve toplantıları birleştirir; kartı olmayan akademik e-postalara kart açar."""
    n = 0
    akt = sorted(d["actions"].values(), key=lambda a: (not a.get("mail"), a.get("created", 0)))
    for i, a in enumerate(akt):
        if a["id"] not in d["actions"]:
            continue
        for b in akt[i + 1:]:
            if b["id"] in d["actions"] and _ayni_is(a, b):
                if b.get("status") == "done" and a.get("status") != "done":
                    a.update(status="done", doneAt=b.get("doneAt") or simdi_ms())
                for alan in ("mail", "grup", "due", "detail"):
                    if b.get(alan) and not a.get(alan):
                        a[alan] = b[alan]
                del d["actions"][b["id"]]
                n += 1
    tps = sorted(d.get("toplantilar", {}).values(), key=lambda t: t.get("created", 0))
    for i, a in enumerate(tps):
        if a["id"] not in d["toplantilar"]:
            continue
        for b in tps[i + 1:]:
            if b["id"] in d["toplantilar"] and a.get("tarih") == b.get("tarih") and _benzer(a.get("konu"), b.get("konu"), 0.4):
                yeni, eski = (b, a) if b.get("son_mail_tarihi", "") > a.get("son_mail_tarihi", "") else (a, b)
                for alan in ("konu", "saat", "bitis", "yer", "baglanti", "duzenleyen", "gundem", "durum", "son_mail_tarihi"):
                    if yeni.get(alan):
                        a[alan] = yeni[alan]
                a["bildirildi"] = a.get("bildirildi") or b.get("bildirildi")
                a["mails"] = list(dict.fromkeys((a.get("mails") or []) + (b.get("mails") or [])))
                del d["toplantilar"][b["id"]]
                n += 1
    for k in d.get("akademik", {}).values():
        no = k.get("gonderi_no", "")
        kullanilan = {g.get("mail") for g in k.get("gecmis", [])}
        for g in k.get("gecmis", []):
            yanlis = d["mails"].get(g.get("mail"))
            if no and yanlis and not _no_konuda(no, yanlis):
                dm = _dogru_mail(d, no, g["mail"], kullanilan)
                if dm != g["mail"]:
                    if yanlis.get("akademik") == k["id"]:
                        yanlis.pop("akademik", None)
                        yanlis["summary"] = yanlis.get("subject", "")
                    g["mail"] = dm
                    g["date"] = d["mails"][dm].get("date", g.get("date"))
                    d["mails"][dm]["akademik"] = k["id"]
                    kullanilan.add(dm)
                    n += 1
        k["gecmis"].sort(key=lambda g: g.get("date", ""))
        if k["gecmis"]:
            k["son_mail"] = k["gecmis"][-1].get("mail", "")
        gc = k["gecmis"]
        if (len(gc) >= 2 and gc[-1].get("karar") in ("gonderildi", "degerlendirmede")
                and gc[-2].get("karar") in ("kucuk_revizyon", "buyuk_revizyon") and k.get("_rev_kapandi") != gc[-1].get("mail")):
            for y in k.get("yapilacaklar", []):
                if not y["done"]:
                    y.update(done=True, otomatik=True)
                    n += 1
            k["_rev_kapandi"] = gc[-1].get("mail")
            if k.get("_son_tarih_kaynak", "") <= gc[-2].get("date", "") or not k.get("_son_tarih_kaynak"):
                k["son_tarih"] = ""
    for m in list(d["mails"].values()):
        if m.get("category") == "akademik" and not m.get("akademik") and m.get("kaynak_id"):
            akademik_isle(d, [_akademik_tahmin(m)])
            n += 1
    return n


def toplanti_isle(d, liste):
    """E-postalarda geçen toplantıları kaydeder; aynı toplantının sonraki e-postası (saat değişikliği, iptal) kaydı günceller."""
    n = 0
    for x in liste:
        if not isinstance(x, dict) or not _tarih(x.get("tarih")):
            continue
        anah = anahtar(x.get("key") or f'{x.get("konu")}-{x.get("tarih")}')
        tid = "t-" + anah
        if tid not in d["toplantilar"]:
            es = next((t for t in d["toplantilar"].values() if t.get("tarih") == _tarih(x.get("tarih"))
                       and _benzer(t.get("konu"), x.get("konu") or x.get("key"), 0.4)), None)
            if es:
                tid = es["id"]
        cur = d["toplantilar"].get(tid) or {"id": tid, "mails": [], "bildirildi": False, "created": simdi_ms()}
        tarih = str(x.get("date") or "")
        yeni = tarih >= cur.get("son_mail_tarihi", "")
        for alan, f in (("konu", str), ("tarih", _tarih), ("saat", _saat), ("bitis", _saat), ("yer", str),
                        ("duzenleyen", str), ("gundem", str), ("bildirim_son_tarih", _tarih)):
            v = f(x.get(alan) or "")
            if v and (yeni or not cur.get(alan)):
                cur[alan] = v[:500] if isinstance(v, str) else v
        b = str(x.get("baglanti") or "")
        if b.startswith("https://") and (yeni or not cur.get("baglanti")):
            cur["baglanti"] = b[:500]
        if "katilim_bildirimi" in x and (yeni or "katilim_bildirimi" not in cur):
            cur["katilim_bildirimi"] = bool(x["katilim_bildirimi"])
        if yeni:
            cur["durum"] = "iptal" if x.get("durum") == "iptal" else "planli"
            cur["son_mail_tarihi"] = tarih
        cur.setdefault("durum", "planli")
        mid = ("m-" + kisa_id(x["mail"])) if x.get("mail") else ""
        if mid and mid not in cur["mails"]:
            cur["mails"].append(mid)
        cur["updated"] = simdi_ms()
        d["toplantilar"][tid] = cur
        n += 1
    return n


def _bagli_aksiyonlari_kapat(d, g):
    """Cevaplanan bir grup ya da tek e-postaya bağlı açık aksiyonları kendiliğinden tamamlar."""
    for a in d["actions"].values():
        if a.get("status") == "done":
            continue
        if (a.get("grup") and a["grup"] == g["id"]) or (g.get("mail") and a.get("mail") == g["mail"]):
            a.update(status="done", doneAt=simdi_ms(), otomatik=True)


def grup_guncelle(gid, **alanlar):
    with degistir() as d:
        g = d["groups"].get(gid)
        if not g:
            raise SystemExit(f"Grup bulunamadı: {gid}")
        g.update(alanlar)
        g["updated"] = simdi_ms()
        if g.get("status") == "answered":
            _bagli_aksiyonlari_kapat(d, g)
        return g


def _konu(s):
    return re.sub(r"^((re|fw|fwd|ynt|ilt|ilet|tr)\s*:\s*)+", "", str(s or "").strip(), flags=re.I).lower()


def _dakika(s):
    try:
        return dt.datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M").timestamp() / 60
    except ValueError:
        return None


def tekillestir(d):
    """Aynı e-postanın iki kaydını (eski Gmail kaydı + Outlook kaydı) teke indirir; Outlook kaydını tutar."""
    def outlook_mu(m):
        k = str(m.get("kaynak_id") or "")
        return bool(k) and not k.isdigit() and len(k) > 40
    kovalar = {}
    for m in d["mails"].values():
        kovalar.setdefault((str(m.get("from", "")).lower(), _konu(m.get("subject"))), []).append(m)
    silinen = 0
    for liste in kovalar.values():
        if len(liste) < 2:
            continue
        liste.sort(key=lambda m: (not outlook_mu(m), m.get("date", "")))
        tutulan = []
        for m in liste:
            dk = _dakika(m.get("date"))
            es = next((t for t in tutulan if dk is not None and _dakika(t.get("date")) is not None
                       and abs(_dakika(t.get("date")) - dk) <= 15), None)
            if es is None:
                tutulan.append(m)
                continue
            for alan in ("group", "needsReply"):
                if m.get(alan) and not es.get(alan):
                    es[alan] = m[alan]
            for g in d["groups"].values():
                if g.get("mail") == m["id"]:
                    g["mail"] = es["id"]
            del d["mails"][m["id"]]
            silinen += 1
    return silinen


def plan_kaydet(gid, plan):
    p = {
        "structure": [{"heading": str(s.get("heading") or ""), "points": [str(x) for x in s.get("points") or []]}
                      for s in plan.get("structure") or []][:8],
        "questions": [str(q) for q in plan.get("questions") or []][:6],
        "individual": [{"name": str(i.get("name") or ""), "email": str(i.get("email") or ""), "reason": str(i.get("reason") or "")}
                       for i in plan.get("individual") or []][:15],
    }
    grup_guncelle(gid, plan=p, answers={})
    return f"Plan kaydedildi: {len(p['structure'])} başlık, {len(p['questions'])} soru."


def cevap_kaydet(gid, veri):
    grup_guncelle(gid, answers={str(k): str(v) for k, v in (veri.get("answers") or {}).items()},
                  notes=str(veri.get("notes") or ""))
    return "Cevaplar kaydedildi."


def taslak_kaydet(gid, t):
    with degistir() as d:
        g = d["groups"].get(gid)
        if not g:
            raise SystemExit(f"Grup bulunamadı: {gid}")
        g["draft"] = {"subject": str(t.get("subject") or "")[:255], "body": str(t.get("body") or "")}
        if g.get("status") != "answered":
            g["status"] = "drafted"
        g["updated"] = simdi_ms()
    return "Taslak metni kaydedildi."


def okuma_ayari(gun=None):
    a = ayarlar()
    gun = max(1, min(60, int(gun or a.get("gun") or 1)))
    return {"gun": gun, "en_fazla": max(1, min(200, int(a.get("en_fazla") or 60))),
            "baslangic": (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=gun)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "universite_adresi": a.get("universite_adresi") or ""}


def _yerel(iso):
    try:
        return dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return str(iso or "")


def gelen_kaydet(ham, beklenen=None):
    """Microsoft 365 outlook_email_search sonuçlarını toplayıcının ortak biçimine çevirir."""
    if isinstance(ham, dict):
        ham = ham.get("value") or ham.get("items") or ham.get("emails") or [ham]
    liste, gorulen, eksik, kayit = [], set(), 0, 0
    for m in ham if isinstance(ham, list) else []:
        if not isinstance(m, dict) or ("subject" not in m and "sender" not in m and "from" not in m):
            continue
        mid = str(m.get("id") or m.get("internetMessageId") or m.get("uri") or "")
        if not mid or not (m.get("receivedDateTime") or m.get("date")):
            eksik += 1
            continue
        kayit += 1
        if mid in gorulen:
            continue
        gorulen.add(mid)
        gonderen = m.get("sender") if isinstance(m.get("sender"), str) else m.get("from")
        if isinstance(gonderen, dict):
            gonderen = (gonderen.get("emailAddress") or gonderen).get("address", "")
        link = str(m.get("webLink") or m.get("link") or "")
        liste.append({"id": mid, "from": str(gonderen or ""), "name": str(m.get("senderName") or m.get("name") or ""),
                      "subject": str(m.get("subject") or ""), "date": _yerel(m.get("receivedDateTime") or m.get("date") or ""),
                      "summary": str(m.get("summary") or m.get("bodyPreview") or "")[:900],
                      "link": link if link.startswith("https://") else "",
                      "okundu": m.get("isRead") if isinstance(m.get("isRead"), bool) else None})
    if eksik:
        raise SystemExit(f"Sayım tutmadı: {eksik} e-postada kimlik ya da tarih eksik. Dosya kaydedilmedi.")
    if beklenen is not None and kayit != beklenen:
        raise SystemExit(f"Sayım tutmadı: Outlook {beklenen} e-posta verdi, dosyada {kayit} e-posta var. "
                         "Dosya kaydedilmedi.")
    klasor = os.path.join(DATA, "gelen")
    os.makedirs(klasor, exist_ok=True)
    yol = os.path.join(klasor, f"{bugun()}.json")
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=1)
    return f"Kaydedildi: {os.path.relpath(yol, KOK).replace(os.sep, '/')} ({len(liste)} e-posta, Outlook)"


def metin_ozeti(d):
    return hashlib.sha1((d.get("subject", "") + "\n" + d.get("body", "")).encode("utf-8")).hexdigest()[:16]


def html_govde(metin):
    import html as h
    return "".join("<p>" + h.escape(p).replace("\n", "<br>") + "</p>" for p in metin.strip().split("\n\n") if p.strip())


def tekil_grup(mid):
    """Tek bir e-postaya cevap vermek için, grup akışını kullanan tek kişilik bir 'grup' açar."""
    with degistir() as d:
        m = d["mails"].get(mid)
        if not m:
            raise SystemExit(f"E-posta bulunamadı: {mid}")
        gid = "g-tek-" + mid[2:] if mid.startswith("m-") else "g-tek-" + kisa_id(mid)
        if gid not in d["groups"]:
            d["groups"][gid] = {
                "id": gid, "tekil": True, "mail": mid, "kaynak_id": m.get("kaynak_id", ""),
                "title": "Cevap: " + (m.get("subject") or "(konusuz)"), "category": kat(m.get("category")),
                "question": m.get("summary") or m.get("subject") or "", "count": 1,
                "senders": [{"name": m.get("name", ""), "email": m.get("from", "")}],
                "samples": [m.get("summary", "")] if m.get("summary") else [],
                "orijinal_konu": m.get("subject", ""), "status": "open", "updated": simdi_ms(),
            }
        return gid


def mail_bul(metin):
    t = metin.lower()
    d = oku()
    return [{"id": m["id"], "date": m.get("date"), "from": m.get("from"), "name": m.get("name"), "subject": m.get("subject"),
             "summary": (m.get("summary") or "")[:160]}
            for m in sorted(d["mails"].values(), key=lambda m: m.get("date", ""), reverse=True)
            if t in " ".join(str(m.get(k, "")) for k in ("from", "name", "subject", "summary")).lower()][:10]


def _gonderilenler(g):
    """Bu gruba daha önce gönderilmiş adresler (küçük harf). Eski kayıtlarda listeden ilk `count` gönderen sayılır."""
    s = g.get("sent") or {}
    if "alicilar" in s:
        return {str(x).lower() for x in s["alicilar"]}
    adr = [x["email"].strip().lower() for x in g.get("senders", []) if "@" in (x.get("email") or "")]
    return set(adr[: int(s.get("count") or 0)]) if s else set()


def gonderim_paketi(gid, hedef="tum"):
    if hedef not in ("tum", "kalan", "deneme"):
        raise SystemExit("hedef tum, kalan ya da deneme olmalı")
    g = oku()["groups"].get(gid)
    if not g:
        raise SystemExit(f"Grup bulunamadı: {gid}")
    d = g.get("draft") or {}
    if not d.get("subject") or not d.get("body"):
        raise SystemExit("Bu grubun konu ve metni hazır değil: önce cevap yazılmalı.")
    haric = {str(x).lower() for x in g.get("haric") or []}
    adres = list(dict.fromkeys(s["email"].strip() for s in g.get("senders", [])
                               if "@" in (s.get("email") or "") and s["email"].strip().lower() not in haric))
    a = ayarlar()
    once = g.get("sent") or {}
    if hedef == "deneme":
        kendi = (a.get("universite_adresi") or "").strip()
        if not kendi:
            raise SystemExit("config.json'da universite_adresi yok: deneme gönderimi yapılamaz.")
        return {"grup": gid, "hedef": "deneme", "tekil": False, "to": kendi, "yanit_id": "",
                "subject": "[Deneme] " + d["subject"], "body_text": d["body"], "body_html": html_govde(d["body"]),
                "alicilar": [], "bcc_parcalari": [], "toplam": 0, "zaten_gonderildi": False, "onceki_gonderim": None}
    if hedef == "kalan":
        gitti = _gonderilenler(g)
        adres = [x for x in adres if x.lower() not in gitti]
        if not adres:
            raise SystemExit("Bu grupta cevabı henüz gönderilmemiş alıcı yok.")
    secili = {x.lower() for x in adres}
    alicilar = [{"name": s.get("name", ""), "email": s.get("email", "")} for s in g.get("senders", [])
                if (s.get("email") or "").strip().lower() in secili]
    if g.get("tekil"):
        ogr = adres[0] if adres else ""
        return {
            "grup": gid, "hedef": hedef, "tekil": True, "to": ogr, "yanit_id": g.get("kaynak_id") or "",
            "subject": d["subject"], "body_text": d["body"], "body_html": html_govde(d["body"]),
            "alicilar": alicilar, "bcc_parcalari": [], "toplam": 1 if ogr else 0,
            "zaten_gonderildi": hedef == "tum" and once.get("hash") == metin_ozeti(d), "onceki_gonderim": once or None,
        }
    return {
        "grup": gid, "hedef": hedef, "tekil": False,
        "to": (a.get("universite_adresi") or "").strip(),
        "subject": d["subject"], "body_text": d["body"], "body_html": html_govde(d["body"]),
        "alicilar": alicilar,
        "bcc_parcalari": [adres[i:i + 49] for i in range(0, len(adres), 49)],
        "toplam": len(adres),
        "zaten_gonderildi": hedef == "tum" and once.get("hash") == metin_ozeti(d), "onceki_gonderim": once or None,
    }


def gonderildi_kaydet(gid, adet, kanal, eksik=False, hedef="tum", parcalar=None):
    """Gönderimi kaydeder. `parcalar`: başarıyla giden BCC parçalarının 1'den başlayan sıra numaraları (boşsa hepsi)."""
    simdi = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    if hedef == "deneme":
        with degistir() as d:
            g = d["groups"].get(gid)
            if not g:
                raise SystemExit(f"Grup bulunamadı: {gid}")
            g["deneme"] = {"at": simdi, "kanal": kanal}
        return f"Deneme gönderimi kaydedildi ({kanal}); öğrencilere bir şey gitmedi."
    p = gonderim_paketi(gid, hedef)
    if p["tekil"]:
        giden = [p["to"]] if p["to"] and not eksik else []
    else:
        sira = set(parcalar) if parcalar else set(range(1, len(p["bcc_parcalari"]) + 1))
        giden = [a for i, parca in enumerate(p["bcc_parcalari"], 1) if i in sira for a in parca]
        eksik = eksik or len(sira) < len(p["bcc_parcalari"])
    with degistir() as d:
        g = d["groups"].get(gid)
        if not g:
            raise SystemExit(f"Grup bulunamadı: {gid}")
        onceki = _gonderilenler(g)
        tum = onceki | {a.lower() for a in giden}
        gecmis = list((g.get("sent") or {}).get("gecmis") or [])
        gecmis.append({"at": simdi, "count": len(giden), "hedef": hedef, "kanal": kanal, **({"eksik": True} if eksik else {})})
        g["sent"] = {"at": simdi, "count": len(tum), "kanal": kanal, "hash": metin_ozeti(g.get("draft") or {}),
                     "alicilar": sorted(tum), "gecmis": gecmis[-20:], **({"eksik": True} if eksik else {})}
        haric = {str(x).lower() for x in g.get("haric") or []}
        kalan = [s for s in g.get("senders", []) if "@" in (s.get("email") or "")
                 and s["email"].strip().lower() not in tum and s["email"].strip().lower() not in haric]
        if not eksik and not kalan:
            g["status"] = "answered"
            _bagli_aksiyonlari_kapat(d, g)
        g["updated"] = simdi_ms()
    return f"Gönderim kaydedildi: {len(giden)} alıcı ({kanal})" + ("; bazı parçalar gitmedi." if eksik else ".")


def ozet():
    d = oku()
    r = d["reports"].get(bugun()) or (d["reports"][max(d["reports"])] if d["reports"] else None)
    satir = []
    if r:
        satir.append(f"Rapor ({r['date']}): {r['headline']}")
        satir.append(f"E-posta: {r.get('total', 0)}")
    acik_g = sorted((g for g in d["groups"].values() if g.get("status") != "answered"), key=lambda g: -g.get("count", 0))
    if acik_g:
        satir.append("Bekleyen gruplar: " + "; ".join(f"{g.get('title', '')} ({g.get('count', 0)})" for g in acik_g[:3]))
    t = bugun()
    acil = [a for a in d["actions"].values() if a.get("status") != "done" and a.get("due") and a["due"] <= t]
    if acil:
        satir.append("Bugün/gecikmiş: " + "; ".join(f"{a['title']} ({a['due']})" for a in acil[:5]))
    ak = [k for k in d.get("akademik", {}).values() if k.get("durum") == "acik"]
    if ak:
        satir.insert(1 if r else 0, "Akademik: " + "; ".join(
            f"{k.get('baslik') or k.get('gonderi_no')} ({k.get('karar')}{', son tarih ' + k['son_tarih'] if k.get('son_tarih') else ''})"
            for k in sorted(ak, key=lambda k: k.get("son_tarih") or "9999")[:4]))
    yakin = (dt.date.today() + dt.timedelta(days=7)).isoformat()
    tp = sorted((x for x in d.get("toplantilar", {}).values() if x.get("durum") != "iptal" and t <= x.get("tarih", "") <= yakin),
                key=lambda x: (x["tarih"], x.get("saat", "")))
    if tp:
        satir.append("Bu haftaki toplantılar: " + "; ".join(f"{x['tarih']} {x.get('saat', '')} {x.get('konu', '')}".strip() for x in tp[:5]))
    return "\n".join(satir) or "Henüz veri yok."


def _bayrak(argv, ad):
    if ad in argv:
        i = argv.index(ad)
        if i + 1 < len(argv):
            return argv[i + 1]
    return None


def main(argv):
    os.makedirs(os.path.join(DATA, "is"), exist_ok=True)
    if not argv:
        print(__doc__)
        return 1
    k = argv[0]
    if k == "ozet":
        print(ozet())
    elif k == "gruplar":
        d = oku()
        sinir = simdi_ms() - 14 * 86400 * 1000  # cevaplananlardan son 2 hafta
        acik = [{"key": g["id"][2:], "title": g["title"], "question": g.get("question", ""), "count": g.get("count", 0),
                 "status": g.get("status"), "gonderildi": (g.get("sent") or {}).get("at")}
                for g in d["groups"].values() if not g.get("tekil") and (g.get("status") != "answered" or g.get("updated", 0) >= sinir)]
        print(json.dumps(acik, ensure_ascii=False, indent=1))
    elif k == "grup-goster":
        gid = argv[1] if argv[1].startswith("g-") else "g-" + argv[1]
        g = oku()["groups"].get(gid)
        if not g:
            print(f"Grup bulunamadı: {gid}")
            return 1
        g = dict(g, imza=ayarlar().get("imza", ""))
        print(json.dumps(g, ensure_ascii=False, indent=1))
    elif k == "uygula":
        kaynak = argv[argv.index("--kaynak") + 1] if "--kaynak" in argv else "elle"
        print(uygula(json_oku(argv[1]), kaynak))
    elif k == "uygula-bekleyen":
        yol = os.path.join(DATA, "is", f"analiz-{bugun()}.json")
        if not os.path.exists(yol):
            print("Bugünün analiz dosyası yok.")
            return 0
        rapor = oku()["reports"].get(bugun()) or {}
        if rapor.get("created", 0) >= os.path.getmtime(yol) * 1000:
            print("Bugünün analizi zaten panoda.")
            return 0
        print("Panoya işlenmemiş analiz bulundu, işleniyor: " + uygula(json_oku(yol), argv[1] if len(argv) > 1 else "zamanlanmis"))
        print(ozet())
    elif k == "okuma-ayari":
        gun = None
        if "--gun" in argv:
            try:
                gun = int(argv[argv.index("--gun") + 1])
            except (IndexError, ValueError):
                raise SystemExit("Kullanım: okuma-ayari [--gun <1-60>]")
        print(json.dumps(okuma_ayari(gun), ensure_ascii=False))
    elif k == "gelen-kaydet":
        beklenen = None
        if "--beklenen" in argv:
            try:
                beklenen = int(argv[argv.index("--beklenen") + 1])
            except (IndexError, ValueError):
                raise SystemExit("Kullanım: gelen-kaydet <ham.json> [--beklenen <sayı>]")
        print(gelen_kaydet(json_oku(argv[1]), beklenen))
    elif k == "yeni-ayikla":
        print(json.dumps(yeni_ayikla(argv[1], hepsi="--hepsi" in argv), ensure_ascii=False))
    elif k == "tekillestir":
        with degistir() as d:
            print(f"{tekillestir(d)} yinelenen e-posta kaydı kaldırıldı; {kayitlari_temizle(d)} kayıt birleştirildi.")
    elif k == "aksiyon-tamamla":
        with degistir() as d:
            a = d["actions"].get(argv[1])
            if not a:
                raise SystemExit(f"Aksiyon bulunamadı: {argv[1]}")
            a.update(status="done", doneAt=simdi_ms())
        print("Aksiyon tamamlandı.")
    elif k == "mail-bul":
        print(json.dumps(mail_bul(" ".join(argv[1:])), ensure_ascii=False, indent=1))
    elif k == "tekil-grup":
        print(tekil_grup(argv[1]))
    elif k == "gonderim-paketi":
        gid = argv[1] if argv[1].startswith("g-") else "g-" + argv[1]
        print(json.dumps(gonderim_paketi(gid, _bayrak(argv, "--hedef") or "tum"), ensure_ascii=False, indent=1))
    elif k == "taslak-baglanti-kaydet":
        gid = argv[1] if argv[1].startswith("g-") else "g-" + argv[1]
        linkler = [u for u in argv[2:] if u.startswith("https://")]
        g = oku()["groups"].get(gid) or {}
        grup_guncelle(gid, draftLinks=linkler, status=g.get("status") if g.get("status") == "answered" else "drafted")
        print(f"{len(linkler)} taslak bağlantısı kaydedildi.")
    elif k == "gonderildi-kaydet":
        gid = argv[1] if argv[1].startswith("g-") else "g-" + argv[1]
        prc = _bayrak(argv, "--parcalar")
        try:
            prc = [int(x) for x in prc.split(",") if x.strip()] if prc else None
        except ValueError:
            raise SystemExit("--parcalar 1,2 biçiminde olmalı")
        print(gonderildi_kaydet(gid, argv[2], argv[3], eksik="eksik" in argv[4:], hedef=_bayrak(argv, "--hedef") or "tum", parcalar=prc))
    elif k in ("plan-kaydet", "cevap-kaydet", "taslak-kaydet"):
        gid = argv[1] if argv[1].startswith("g-") else "g-" + argv[1]
        f = {"plan-kaydet": plan_kaydet, "cevap-kaydet": cevap_kaydet, "taslak-kaydet": taslak_kaydet}[k]
        print(f(gid, json_oku(argv[2])))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
