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
  python tools/veri.py gelen-kaydet <ham.json>          # Outlook arama sonuçlarını data/gelen/<tarih>.json'a yazar
  python tools/veri.py uygula-bekleyen [kaynak]        # bugünün analizi panoya işlenmemişse işler (sabah betiği)
  python tools/veri.py taslak-baglanti-kaydet <grup> <bağlantı>...   # Outlook taslak bağlantılarını kaydeder
  python tools/veri.py mail-bul <aranan metin>         # gönderen/konu/özette arar (tekil cevap için)
  python tools/veri.py tekil-grup <mail-id>             # tek bir e-postaya cevap için tek kişilik grup açar
  python tools/veri.py gonderim-paketi <grup>          # gönderilecek konu, HTML metin ve 49'arlı BCC parçaları
  python tools/veri.py gonderildi-kaydet <grup> <adet> <kanal> [eksik]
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
KATEGORILER = ("ogrenci", "idari", "toplanti", "takip", "diger")
ONCELIK = ("yuksek", "orta", "dusuk")
BOS = {"mails": {}, "groups": {}, "actions": {}, "reports": {}}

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
            if aid in d["actions"]:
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
        tekillestir(d)
        if r or mails:
            d["reports"][bugun()] = {
                "date": bugun(), "by": kaynak, "headline": str(r.get("headline") or ""),
                "highlights": [str(x) for x in (r.get("highlights") or [])][:6],
                "plan": [{"text": str(p.get("text") if isinstance(p, dict) else p or "")} for p in (r.get("plan") or [])][:8],
                "counts": {k: int((r.get("counts") or {}).get(k) or 0) for k in KATEGORILER},
                "total": int(r.get("total") or len(mails)), "created": simdi_ms(),
            }
        # en fazla 1500 e-posta ve 60 rapor tut
        if len(d["mails"]) > 1500:
            for k in sorted(d["mails"], key=lambda k: d["mails"][k].get("date", ""))[:-1500]:
                del d["mails"][k]
        for k in sorted(d["reports"])[:-60]:
            del d["reports"][k]
    return f"{len(mails)} e-posta işlendi; {yeni_g} yeni, {gunc_g} büyüyen soru grubu; {yeni_a} yeni aksiyon."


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


def gelen_kaydet(ham):
    """Microsoft 365 outlook_email_search sonuçlarını toplayıcının ortak biçimine çevirir."""
    if isinstance(ham, dict):
        ham = ham.get("value") or ham.get("items") or ham.get("emails") or [ham]
    liste, gorulen = [], set()
    for m in ham if isinstance(ham, list) else []:
        if not isinstance(m, dict) or ("subject" not in m and "sender" not in m and "from" not in m):
            continue
        mid = str(m.get("id") or m.get("internetMessageId") or m.get("uri") or "")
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


def gonderim_paketi(gid):
    g = oku()["groups"].get(gid)
    if not g:
        raise SystemExit(f"Grup bulunamadı: {gid}")
    d = g.get("draft") or {}
    if not d.get("subject") or not d.get("body"):
        raise SystemExit("Bu grubun konu ve metni hazır değil: önce cevap yazılmalı.")
    adres = list(dict.fromkeys(s["email"].strip() for s in g.get("senders", []) if "@" in (s.get("email") or "")))
    a = ayarlar()
    once = g.get("sent") or {}
    if g.get("tekil"):
        ogr = adres[0] if adres else ""
        return {
            "grup": gid, "tekil": True, "to": ogr, "yanit_id": g.get("kaynak_id") or "",
            "subject": d["subject"], "body_text": d["body"], "body_html": html_govde(d["body"]),
            "alicilar": [{"name": s.get("name", ""), "email": s.get("email", "")} for s in g.get("senders", [])],
            "bcc_parcalari": [], "toplam": 1 if ogr else 0,
            "zaten_gonderildi": once.get("hash") == metin_ozeti(d), "onceki_gonderim": once or None,
        }
    return {
        "grup": gid, "tekil": False,
        "to": (a.get("universite_adresi") or "").strip(),
        "subject": d["subject"], "body_text": d["body"], "body_html": html_govde(d["body"]),
        "alicilar": [{"name": s.get("name", ""), "email": s.get("email", "")} for s in g.get("senders", []) if "@" in (s.get("email") or "")],
        "bcc_parcalari": [adres[i:i + 49] for i in range(0, len(adres), 49)],
        "toplam": len(adres),
        "zaten_gonderildi": once.get("hash") == metin_ozeti(d), "onceki_gonderim": once or None,
    }


def gonderildi_kaydet(gid, adet, kanal, eksik=False):
    with degistir() as d:
        g = d["groups"].get(gid)
        if not g:
            raise SystemExit(f"Grup bulunamadı: {gid}")
        g["sent"] = {"at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "count": int(adet), "kanal": kanal,
                     "hash": metin_ozeti(g.get("draft") or {}), **({"eksik": True} if eksik else {})}
        if not eksik:
            g["status"] = "answered"
            _bagli_aksiyonlari_kapat(d, g)
        g["updated"] = simdi_ms()
    return f"Gönderim kaydedildi: {adet} alıcı ({kanal})."


def ozet():
    d = oku()
    r = d["reports"].get(bugun()) or (d["reports"][max(d["reports"])] if d["reports"] else None)
    satir = []
    if r:
        satir.append(f"Rapor ({r['date']}): {r['headline']}")
        satir.append(f"E-posta: {r.get('total', 0)}")
    acik_g = sorted((g for g in d["groups"].values() if g.get("status") != "answered"), key=lambda g: -g.get("count", 0))
    if acik_g:
        satir.append("Bekleyen gruplar: " + "; ".join(f"{g['title']} ({g.get('count', 0)})" for g in acik_g[:3]))
    t = bugun()
    acil = [a for a in d["actions"].values() if a.get("status") != "done" and a.get("due") and a["due"] <= t]
    if acil:
        satir.append("Bugün/gecikmiş: " + "; ".join(f"{a['title']} ({a['due']})" for a in acil[:5]))
    return "\n".join(satir) or "Henüz veri yok."


def main(argv):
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
        print(gelen_kaydet(json_oku(argv[1])))
    elif k == "tekillestir":
        with degistir() as d:
            print(f"{tekillestir(d)} yinelenen e-posta kaydı kaldırıldı.")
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
        print(json.dumps(gonderim_paketi(gid), ensure_ascii=False, indent=1))
    elif k == "taslak-baglanti-kaydet":
        gid = argv[1] if argv[1].startswith("g-") else "g-" + argv[1]
        linkler = [u for u in argv[2:] if u.startswith("https://")]
        g = oku()["groups"].get(gid) or {}
        grup_guncelle(gid, draftLinks=linkler, status=g.get("status") if g.get("status") == "answered" else "drafted")
        print(f"{len(linkler)} taslak bağlantısı kaydedildi.")
    elif k == "gonderildi-kaydet":
        gid = argv[1] if argv[1].startswith("g-") else "g-" + argv[1]
        print(gonderildi_kaydet(gid, argv[2], argv[3], eksik=len(argv) > 4 and argv[4] == "eksik"))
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
