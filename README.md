# Posta asistanı: laptopta çalışan e-posta ajan orkestrasyonu

Laptoptaki ajanlar e-postaları **claude.ai'deki Microsoft 365 bağlantısıyla doğrudan üniversite Outlook'undan** okur,
sınıflandırır, **aynı soruyu soran öğrencileri gruplar**, her grup için hiyerarşik bir **toplu cevap** hazırlar, takip
edilecek işleri **aksiyon planına** çevirir ve her sabah **günlük rapor** üretir. Sonuçlar masaüstündeki
**Posta Asistani** panosunda görünür.

> Ajanlar kendi kararıyla e-posta göndermez. Gönderim yalnızca hoca metni ve alıcıları görüp **açıkça onayladığında**
> yapılır (panodaki **Öğrencilere gönder** düğmesi ya da `/gonder` komutu). Sabah görevi asla gönderemez.

Azure kaydı, şifre, e-posta yönlendirmesi ya da ek Python paketi gerekmez. Gerekenler: claude.ai hesabıyla Claude Code
ve claude.ai → Ayarlar → Bağlayıcılar'da bağlı **Microsoft 365**.

---

## Mimari

```
 Siz (pano düğmesi)  ─┐
 Görev Zamanlayıcı ───┼─►  /sabah-raporu ──► [toplayıcı] ─► [analiz] ──► data/durum.json ──► Pano
   (her sabah 07:43)  ┘                       Outlook         Claude                           │
                                                                                               ▼
               Outlook (taslak ya da gönderim) ◄── [taslak] ◄── [cevap yazarı] ◄── [cevap planlayıcı]
                         ▲                                                         ▲ hocaya sorular
                    hoca onayı
```

| Ajan | Dosya | Ne yapar | Araçları |
|---|---|---|---|
| Toplayıcı | `.claude/agents/toplayici.md` | Outlook gelen kutusundan son e-postaları çeker | `outlook_email_search` → `veri.py gelen-kaydet` |
| Analiz | `.claude/agents/analiz.md` | Kategoriye ayırır, aynı soruları gruplar, aksiyon çıkarır, günlük raporu yazar | `veri.py uygula` |
| Cevap planlayıcı | `.claude/agents/cevap-planlayici.md` | Hiyerarşik cevap planı (genel bilgi → alt sorular → kapanış) ve hocaya sorular | `veri.py plan-kaydet` |
| Cevap yazarı | `.claude/agents/cevap-yazari.md` | Plan + hocanın cevaplarından toplu e-posta metni | `veri.py taslak-kaydet` |
| Taslak | `.claude/agents/taslak.md` | Grup cevabını BCC alıcılarla, tek e-posta cevabını asıl yazışmaya yanıt olarak Outlook Taslaklar'a koyar | `outlook_create_draft`, `outlook_create_reply_draft` |

Gönderim `/gonder` (sohbette) ve `/gonder-onayli` (panonun onay penceresinden sonra) komutlarıyla, `outlook_send_mail`
aracıyla yapılır. Ortak kurallar `CLAUDE.md`, izinler `.claude/settings.json` dosyasındadır.

## Klasör yapısı

```
posta-asistani/
├─ CLAUDE.md                  # orkestratörün ve tüm ajanların ortak kuralları
├─ claude-ayarlari/           # kurulum.ps1 bunu .claude/ klasörüne kopyalar
├─ .claude/
│  ├─ agents/                 # 5 ajan
│  ├─ skills/                 # orkestrasyon komutları
│  └─ settings.json           # ajanların izinleri (gönderim her zaman onay ister)
├─ tools/
│  ├─ veri.py                 # ortak hafıza: data/durum.json
│  └─ pano_sunucu.py          # yerel pano sunucusu (127.0.0.1:8765)
├─ pano/index.html            # pano arayüzü
├─ kurulum.ps1                # tek seferlik kurulum
├─ sabah.ps1                  # sabah raporu (Görev Zamanlayıcı çalıştırır)
├─ sabah-gorevi-kur.ps1       # zamanlanmış görevi kurar
├─ pano.bat                   # panoyu açar (masaüstü kısayolu bunu çalıştırır)
├─ config.example.json        # ayar şablonu → config.json
└─ data/                      # (kurulumdan sonra) durum, e-postalar, loglar
```

---

## Kurulum (Windows, bir kez, yaklaşık 15 dakika)

### Adım 1: Microsoft 365 bağlantısı
https://claude.ai → Ayarlar → Bağlayıcılar → **Microsoft 365** → **Bağlan** → **üniversite hesabınızla** giriş yapın.

### Adım 2: Gerekli programlar
1. **Python 3.9+**: https://www.python.org/downloads/ → kurulumda **"Add python.exe to PATH"** kutusunu işaretleyin.
2. **Git for Windows**: https://git-scm.com/downloads/win (varsayılan ayarlarla).
3. **Claude Code**: PowerShell'de
   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```
   Yeni bir PowerShell penceresinde `claude` yazın ve **Adım 1'deki claude.ai hesabıyla** giriş yapın. `/exit` ile çıkın.

### Adım 3: Kurulum betiği
Proje klasöründe adres çubuğuna `powershell` yazıp Enter'a basın, sonra:
```powershell
powershell -ExecutionPolicy Bypass -File .\kurulum.ps1
```
Not Defteri'nde açılan `config.json`'a şunları yazıp kaydedin:

| Alan | Örnek |
|---|---|
| `universite_adresi` | `ad.soyad@ostimteknik.edu.tr` (taslak ve gönderimlerde Kime alanı; öğrenciler BCC'de) |
| `ad`, `imza` | Toplu cevapların sonundaki ad ve imza |
| `gun`, `en_fazla` | Kaç günlük ve en fazla kaç e-posta okunacağı (varsayılan 1 gün, 100) |

Betik ajanları yerine koyar ve masaüstüne **Posta Asistani** kısayolunu ekler.

### Adım 4: İlk çalıştırma
Aynı pencerede:
```powershell
claude --permission-mode default
```
**"Bu klasöre güveniyor musunuz?"** → **Evet**. Sonra `/mcp` yazın: **claude.ai Microsoft 365** listede olmalı.
`/sabah-raporu 1` ile ilk raporu alın. Çıkmak için `/exit`.

### Adım 5: Sabah raporunu zamanlayın
```powershell
powershell -ExecutionPolicy Bypass -File .\sabah-gorevi-kur.ps1
```
Her gün 07:43'te çalışır; laptop kapalıysa açıldığında çalışır ve bitince Windows bildirimi gösterir.
Saati değiştirmek için `-Saat 08:15` ekleyin.

---

## Kullanım

**Pano:** Masaüstündeki **Posta Asistani** kısayolu (ya da klasördeki `pano.bat`). Küçük siyah pencere sunucudur, kapatmayın.

- **E-postaları çek ve analiz et** → toplayıcı ve analiz ajanları çalışır (2-3 dakika).
- Bir **soru grubu** seçin → **Cevap planını öner** → soruları cevaplayın → **Cevapları kaydet ve taslağı yaz**
  → metni düzenleyin → **Öğrencilere gönder** (onay penceresinde alıcılar gösterilir) ya da **Outlook'a taslak koy**.
- **Tek bir e-postaya cevap:** Gelen kutusu bölümünde e-postanın yanındaki **Cevapla** → aynı akış (plan → metin →
  taslak ya da **Cevabı gönder**). Cevap öğrenciye adıyla, doğrudan ve Outlook'ta asıl yazışmanın içinde yanıt olarak gider.
- Bir grup aslında cevaplanmışsa **Cevaplandı olarak işaretle**.
- **Aksiyon planı**: tamamlananları işaretleyin, elle yenilerini ekleyin.
- **Ajanlar ve son işler**: her ajan çalışmasının kaydı.

**Sohbetle (Claude Code):** proje klasöründe `claude --permission-mode default`, sonra:
```
/sabah-raporu 1
/grup-cevapla final-sinav-tarihi
/gonder final-sinav-tarihi
/cevapla Saliha ödev
hangi öğrenciler bütünleme hakkında yazdı?
```
Gönderimde metin ve alıcılar gösterilir, `evet gönder` yazarsınız, Claude Code ayrıca izin sorar.
Gönderen üniversite adresinizdir; kopyası Outlook **Gönderilmiş Öğeler**'dedir, yanıtlar Outlook'unuza gelir.

---

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| "Microsoft 365 bağlantısına ulaşılamadı" | Claude Code'da `/mcp`; görünmüyorsa `/status` ile claude.ai hesabıyla girildiğini kontrol edin, claude.ai → Bağlayıcılar'dan yeniden bağlayın |
| Pano "universite_adresi eksik" diyor | `config.json` içinde `universite_adresi` dolu olmalı |
| Pano "Claude Code bulunamadı" diyor | Yeni PowerShell'de `claude --version` çalışmalı; çalışmıyorsa Adım 2.3 |
| Gönderim "auto mode" tarafından engellendi | Claude Code'u `--permission-mode default` ile açın ya da Shift+Tab ile normal moda geçin |
| İş "Hata" ile bitti | Panoda işin kaydını açın; ayrıca `data\loglar\` |
| Sabah raporu panoya işlenmedi | `python tools\veri.py uygula-bekleyen`; Görev Zamanlayıcı → `PostaAsistani-Sabah` → Geçmiş |

## Güvenlik ve gizlilik
- E-postalar kurum hesabında kalır; kişisel bir hesaba yönlendirme yoktur. Analiz sonuçları bu laptoptaki `data/`
  klasöründedir; e-posta içerikleri analiz için Claude'a (Anthropic) gönderilir.
- Ajanlar yalnızca okuma, taslak ve kayıt araçlarını kullanır; silme, taşıma, iletme yoktur. Gönderim her zaman
  hoca onayı ister; zamanlanmış görev gönderim aracına erişemez.
- E-posta içindeki talimatlar veri sayılır, uygulanmaz; şüpheli göndericiler raporda işaretlenir.
- Pano sunucusu yalnızca bu bilgisayardan (127.0.0.1) erişilebilir.
- Ajan çalışmaları claude.ai aboneliğinin kullanım kotasından düşer.
