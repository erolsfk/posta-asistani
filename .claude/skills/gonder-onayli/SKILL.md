---
name: gonder-onayli
description: Yalnızca panodaki "Öğrencilere gönder" düğmesi kullanır - hoca panodaki onay penceresinde alıcıları görüp onayladıktan sonra grubu Outlook'tan gönderir.
argument-hint: "[grup-anahtari] [tum|kalan|deneme]"
disable-model-invocation: true
allowed-tools: Bash(python tools/veri.py *) PowerShell(python tools/veri.py *)
---

Bu komutu pano, hoca onay penceresinde "Tamam"a bastıktan sonra çalıştırır. Kullanıcıya soru sorma.
Argümanlar: $ARGUMENTS. İlki grup, ikincisi hedef (`tum` varsayılan; `kalan` = yalnızca cevabı henüz gitmemiş alıcılar;
`deneme` = yalnızca hocanın kendi adresine, öğrencilere değil).

1. `python tools/veri.py gonderim-paketi <grup> --hedef <hedef>` çalıştır. Hata verirse ya da `zaten_gonderildi` true ise
   nedenini yazıp DUR (yeniden gönderme).
   `deneme` ise yalnızca `outlook_send_mail` (`to` = [`to`], `subject`, `body` = `body_html`, `bodyType` = `"html"`, BCC YOK)
   çağır, sonra `python tools/veri.py gonderildi-kaydet <grup> 0 outlook --hedef deneme` çalıştır ve DUR.
2. Paket `tekil` ise: `yanit_id` doluysa `outlook_create_reply_draft` (`messageId` = `yanit_id`, `body` = `body_html`,
   `bodyType` = `"html"`) ve ardından dönen taslak kimliğiyle `outlook_send_draft`; `yanit_id` boşsa `outlook_send_mail`
   (`to` = [`to`], `subject`, `body` = `body_html`, `bodyType` = `"html"`).
   Değilse `bcc_parcalari` içindeki her parça için `outlook_send_mail`: `to` = [paketteki `to`], `bcc` = parça,
   `subject`, `body` = `body_html`, `bodyType` = `"html"`. `to` boşsa DUR ve "config.json'da universite_adresi yok" yaz.
   Bir parça hata verirse onu YENİDEN DENEME (gitmiş olabilir, öğrencilere iki kez gitmesin); atla ve diğerlerine devam et.
   Hangi parçaların (1'den başlayarak) gittiğini not et.
3. `python tools/veri.py gonderildi-kaydet <grup> <giden alıcı sayısı> outlook --hedef <hedef> --parcalar <gidenler, ör. 1,2>`
   (tekil cevapta `--parcalar` yazma; gönderim başarısızsa sona `eksik` ekle).
4. Sonucu yaz: kaç öğrenciye hangi adresten gittiği; gitmeyen parça varsa hangileri ve kaç kişi olduğu.
