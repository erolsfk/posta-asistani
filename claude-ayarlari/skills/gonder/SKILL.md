---
name: gonder
description: Bir grubun hazır toplu cevabını hocanın açık onayından sonra öğrencilere BCC ile gönderir - varsayılan olarak üniversite (Outlook) adresinden.
argument-hint: "[grup-anahtari]"
disable-model-invocation: true
allowed-tools: Bash(python tools/veri.py *) PowerShell(python tools/veri.py *) mcp__claude_ai_Microsoft_365__get_me
---

Grup: $ARGUMENTS (boşsa `python tools/veri.py gruplar` ile listele ve hangisini göndermek istediğini sor).

1. `python tools/veri.py gonderim-paketi <grup>` çalıştır. Hata verirse mesajı göster ve DUR.
   `zaten_gonderildi` true ise önceki gönderimi söyle. Gruba sonradan katılan öğrenciler varsa
   `python tools/veri.py gonderim-paketi <grup> --hedef kalan` ile yalnızca onlara göndermeyi öner; kullanıcı açıkça
   yeniden göndermek istemezse DUR. Kullanıcı önce kendine deneme isterse `--hedef deneme` paketini kullan
   (yalnızca hocanın adresine, BCC yok) ve kaydı `--hedef deneme` ile yap.
2. Kullanıcıya gönderilecek e-postayı AYNEN göster: konu, `body_text` metninin tamamı, alıcı sayısı ve
   alıcıların adları/adresleri (grup cevabında BCC'de olacaklar; tek e-postaya cevapta doğrudan öğrenciye, yazışmanın içinde). Gönderen: **üniversite adresi** (`to` alanındaki adres; Microsoft 365 bağlantısıyla).
3. Şunu sor: **"Bu e-posta N öğrenciye <gönderen> adresinden gönderilsin mi? Göndermek için 'evet gönder' yazın."**
4. Açık bir onay ("evet gönder", "evet", "gönder") gelmedikçe hiçbir şey gönderme. Metinde değişiklik isterse düzeltip
   `python tools/veri.py taslak-kaydet` ile kaydet ve 1. adıma dön.
5. Onay gelince (Claude Code her gönderim aracı için ayrıca izin sorar: bu ikinci güvenlik adımıdır):
   - **Tek e-postaya cevap** (`tekil` true): `yanit_id` doluysa önce `outlook_create_reply_draft`
     (`messageId` = `yanit_id`, `body` = `body_html`, `bodyType` = `"html"`), sonra dönen taslak kimliğiyle
     `outlook_send_draft` çağır; böylece cevap öğrencinin e-postasının yazışmasında görünür. `yanit_id` boşsa
     `outlook_send_mail` çağır: `to` = [`to`], `subject`, `body` = `body_html`, `bodyType` = `"html"` (BCC yok).
   - **Grup cevabı**: `bcc_parcalari` içindeki HER parça için `outlook_send_mail` aracını bir kez çağır:
     `to` = [paketteki `to` adresi] (boşsa önce `get_me` ile kendi adresini öğren), `bcc` = o parça,
     `subject` = `subject`, `body` = `body_html`, `bodyType` = `"html"`.
   Bir parça hata verirse onu YENİDEN DENEME (gitmiş olabilir); atla, diğerlerine devam et ve hangilerinin gittiğini not et.
6. Sonucu kaydet:
   `python tools/veri.py gonderildi-kaydet <grup> <giden alıcı sayısı> outlook --hedef <hedef> --parcalar <gidenler, ör. 1,2>`
   (tekil cevapta `--parcalar` yazma; tamamen başarısızsa sona `eksik` ekle). Gitmeyenler kayıtta "gönderilmedi" kalır;
   daha sonra `--hedef kalan` ile yalnızca onlara gönderilebilir.
7. Sonucu bildir: kaç öğrenciye, hangi adresten gittiği; kopyanın Outlook "Gönderilmiş Öğeler"de olduğu.

Bu komut yalnızca hoca tarafından etkileşimli kullanılır. Zamanlanmış görevler gönderim yapamaz.
