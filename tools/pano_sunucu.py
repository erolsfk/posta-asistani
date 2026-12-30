"""Yerel pano sunucusu: http://127.0.0.1:8765

Panoyu gösterir, durum.json'u okur ve düğmelere basıldığında Claude Code ajanlarını
(`claude -p "/sabah-raporu"` gibi) arka planda çalıştırır. Yalnızca bu bilgisayardan erişilebilir.
Çalıştırma: python tools/pano_sunucu.py
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import veri  # noqa: E402

PORT = int(os.environ.get("POSTA_PANO_PORT", "8765"))
PANO = os.path.join(veri.KOK, "pano", "index.html")
LOGLAR = os.path.join(veri.DATA, "loglar")
IZINLI = "Bash(python tools/veri.py *),PowerShell(python tools/veri.py *),Bash(python tools\\veri.py *),PowerShell(python tools\\veri.py *),Bash(python3 tools/veri.py *),Bash(py tools/veri.py *),PowerShell(python3 tools/veri.py *),PowerShell(py tools/veri.py *),Read(./**),Edit(./data/is/**),mcp__claude_ai_Microsoft_365__outlook_email_search,mcp__claude_ai_Microsoft_365__read_resource"
ISLER = {}
KILIT = threading.Lock()


def claude_komutu():
    return shutil.which("claude") or shutil.which("claude.exe") or shutil.which("claude.cmd")


def is_baslat(tur, grup="", gun=1, hedef="tum", hepsi=False):
    komutlar = {"sabah": f"/sabah-raporu {gun} panel" + (" hepsi" if hepsi else ""), "plan": f"/cevap-plani {grup}", "yaz": f"/cevap-yaz {grup}",
                "taslak": f"/taslak-olustur {grup}", "gonder": f"/gonder-onayli {grup} {hedef}"}
    ek = {"taslak": ",mcp__claude_ai_Microsoft_365__outlook_create_draft,mcp__claude_ai_Microsoft_365__outlook_create_reply_draft",
          "gonder": ",mcp__claude_ai_Microsoft_365__outlook_send_mail,mcp__claude_ai_Microsoft_365__outlook_create_reply_draft,mcp__claude_ai_Microsoft_365__outlook_send_draft"}
    istem = komutlar.get(tur, "")
    with KILIT:
        if any(i["durum"] == "calisiyor" and i["tur"] == tur and i["grup"] == grup for i in ISLER.values()):
            return None, "Bu iş zaten çalışıyor."
    exe = claude_komutu()
    if True:
        if not exe:
            return None, "Claude Code bulunamadı. README'deki kurulum adımını yapın (claude --version çalışmalı)."
        izin = IZINLI + ek.get(tur, "")
        arg = [exe, "-p", istem, "--model", "sonnet", "--permission-mode", "acceptEdits", "--allowedTools", izin, "--permission-prompts", "none"]
    os.makedirs(LOGLAR, exist_ok=True)
    iid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    log = os.path.join(LOGLAR, f"{iid}-{tur}.log")
    is_ = {"id": iid, "tur": tur, "grup": grup, "durum": "calisiyor", "basladi": int(time.time() * 1000), "kod": None, "log": log}
    with KILIT:
        ISLER[iid] = is_

    def calistir():
        with open(log, "w", encoding="utf-8") as f:
            f.write(f"$ {' '.join(arg)}\n\n")
            f.flush()
            try:
                ortam = dict(os.environ, PYTHONIOENCODING="utf-8")
                p = subprocess.run(arg, cwd=veri.KOK, stdout=f, stderr=subprocess.STDOUT, env=ortam,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=1800)
                kod = p.returncode
            except Exception as e:  # noqa: BLE001
                f.write(f"\nHata: {e}\n")
                kod = -1
        with KILIT:
            is_["kod"] = kod
            is_["durum"] = "bitti" if kod == 0 else "hata"
            is_["bitti"] = int(time.time() * 1000)

    threading.Thread(target=calistir, daemon=True).start()
    return is_, None


def is_ozeti(i):
    kuyruk = ""
    with contextlib.suppress(OSError):
        with open(i["log"], encoding="utf-8", errors="replace") as f:
            kuyruk = f.read()[-2500:]
    return {k: v for k, v in i.items() if k != "log"} | {"kuyruk": kuyruk}


class Isleyici(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def gonder(self, kod, govde, tur="application/json; charset=utf-8"):
        veri_ = govde if isinstance(govde, bytes) else json.dumps(govde, ensure_ascii=False).encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(veri_)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(veri_)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(PANO, "rb") as f:
                return self.gonder(200, f.read(), "text/html; charset=utf-8")
        if self.path == "/api/durum":
            d = veri.oku()
            with KILIT:
                isler = sorted(ISLER.values(), key=lambda i: -i["basladi"])[:6]
            d["isler"] = [is_ozeti(i) for i in isler]
            d["claude"] = bool(claude_komutu())
            a = veri.ayarlar()
            d["outlook"] = bool(a.get("universite_adresi"))
            d["bugun"] = veri.bugun()
            with contextlib.suppress(Exception):
                d["gun"] = veri.okuma_ayari()["gun"]
            d["kanal"] = "outlook"
            d["gonderen"] = a.get("universite_adresi")
            d["ad"] = a.get("ad") or ""
            return self.gonder(200, d)
        self.gonder(404, {"hata": "yok"})

    def do_POST(self):
        # Başka sitelerin bu sunucuya istek atmasını engeller (özel başlık tarayıcıda ön kontrol gerektirir).
        if self.headers.get("X-Pano") != "1" or self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
            return self.gonder(403, {"hata": "izin yok"})
        try:
            boy = int(self.headers.get("Content-Length") or 0)
            g = json.loads(self.rfile.read(boy) or b"{}")
        except ValueError:
            return self.gonder(400, {"hata": "geçersiz JSON"})
        try:
            if self.path == "/api/calistir":
                tur, grup = g.get("tur"), str(g.get("grup") or "")
                if tur == "gonder" and g.get("onay") != "evet":
                    return self.gonder(400, {"hata": "gönderim onayı yok"})
                if tur not in ("sabah", "plan", "yaz", "taslak", "gonder") or (tur != "sabah" and not grup.startswith("g-")):
                    return self.gonder(400, {"hata": "geçersiz iş"})
                try:
                    gun = max(1, min(60, int(g.get("gun") or veri.okuma_ayari()["gun"])))
                except (TypeError, ValueError):
                    return self.gonder(400, {"hata": "geçersiz gün sayısı"})
                hedef = g.get("hedef") or "tum"
                if hedef not in ("tum", "kalan", "deneme"):
                    return self.gonder(400, {"hata": "geçersiz hedef"})
                i, hata = is_baslat(tur, grup, gun, hedef, bool(g.get("hepsi")) and tur == "sabah")
                return self.gonder(409 if hata else 200, {"hata": hata} if hata else is_ozeti(i))
            if self.path == "/api/tekil":
                gid = veri.tekil_grup(str(g.get("id") or ""))
                return self.gonder(200, {"grup": gid})
            if self.path == "/api/aksiyon":
                with veri.degistir() as d:
                    a = d["actions"].get(str(g.get("id")))
                    if a and g.get("sil"):
                        del d["actions"][a["id"]]
                    elif a:
                        a["status"] = "done" if g.get("status") == "done" else "open"
                        a["doneAt"] = veri.simdi_ms() if a["status"] == "done" else None
                return self.gonder(200, {"ok": True})
            if self.path == "/api/aksiyon-ekle":
                baslik = str(g.get("title") or "").strip()[:300]
                if not baslik:
                    return self.gonder(400, {"hata": "başlık boş"})
                with veri.degistir() as d:
                    aid = "a-" + veri.kisa_id(baslik.lower() + str(time.time()))
                    d["actions"][aid] = {"id": aid, "title": baslik, "detail": "", "due": str(g.get("due") or "")[:10],
                                         "priority": g.get("priority") if g.get("priority") in veri.ONCELIK else "orta",
                                         "category": "takip", "status": "open", "source": "Elle eklendi", "created": veri.simdi_ms()}
                return self.gonder(200, {"ok": True})
            if self.path == "/api/grup":
                gid = str(g.get("id") or "")
                alan = {}
                if "answers" in g:
                    alan["answers"] = {str(k): str(v)[:2000] for k, v in (g["answers"] or {}).items()}
                if "notes" in g:
                    alan["notes"] = str(g["notes"])[:4000]
                if "draft" in g:
                    alan["draft"] = {"subject": str(g["draft"].get("subject", ""))[:255], "body": str(g["draft"].get("body", ""))[:50000]}
                if g.get("status") in ("open", "drafted", "answered"):
                    alan["status"] = g["status"]
                if "haric" in g:
                    alan["haric"] = sorted({str(x).strip().lower() for x in g["haric"] or [] if "@" in str(x)})[:500]
                veri.grup_guncelle(gid, **alan)
                return self.gonder(200, {"ok": True})
            if self.path == "/api/akademik":
                with veri.degistir() as d:
                    k = d["akademik"].get(str(g.get("id") or ""))
                    if not k:
                        return self.gonder(404, {"hata": "kayıt yok"})
                    if g.get("sil"):
                        del d["akademik"][k["id"]]
                    else:
                        if g.get("yapilacak"):
                            for y in k["yapilacaklar"]:
                                if y["id"] == g["yapilacak"]:
                                    y["done"] = bool(g.get("done"))
                        if g.get("ekle"):
                            t = str(g["ekle"]).strip()[:300]
                            if t:
                                k["yapilacaklar"].append({"id": "y-" + veri.kisa_id(k["id"] + t.lower() + str(time.time())), "text": t, "done": False})
                        if g.get("durum") in ("acik", "sonuclandi", "arsiv"):
                            k["durum"] = g["durum"]
                        k["updated"] = veri.simdi_ms()
                return self.gonder(200, {"ok": True})
            if self.path == "/api/toplanti":
                with veri.degistir() as d:
                    t = d["toplantilar"].get(str(g.get("id") or ""))
                    if not t:
                        return self.gonder(404, {"hata": "kayıt yok"})
                    if g.get("sil"):
                        del d["toplantilar"][t["id"]]
                    elif "bildirildi" in g:
                        t["bildirildi"] = bool(g["bildirildi"])
                return self.gonder(200, {"ok": True})
        except SystemExit as e:
            return self.gonder(404, {"hata": str(e)})
        self.gonder(404, {"hata": "yok"})


def main():
    with contextlib.suppress(Exception):
        with veri.degistir() as d:
            n = veri.tekillestir(d) + veri.kayitlari_temizle(d)
        if n:
            print(f"{n} yinelenen e-posta kaydı birleştirildi.")
    try:
        sunucu = ThreadingHTTPServer(("127.0.0.1", PORT), Isleyici)
    except OSError:
        print(f"Pano zaten açık: http://127.0.0.1:{PORT}")
        if "--ac" in sys.argv:
            webbrowser.open(f"http://127.0.0.1:{PORT}")
        return
    print(f"Posta asistanı panosu: http://127.0.0.1:{PORT}  (kapatmak için bu pencereyi kapatın)")
    if "--ac" in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    sunucu.serve_forever()


if __name__ == "__main__":
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
