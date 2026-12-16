---
name: gonder-onayli
description: Yalnızca panodaki "Öğrencilere gönder" düğmesi kullanır - hoca panodaki onay penceresinde alıcıları görüp onayladıktan sonra grubu Outlook'tan gönderir.
argument-hint: "[grup-anahtari]"
disable-model-invocation: true
allowed-tools: Bash(python tools/veri.py *) PowerShell(python tools/veri.py *)
---

Bu komutu pano, hoca onay penceresinde "Tamam"a bastıktan sonra çalıştırır. Kullanıcıya soru sorma.

1. `python tools/veri.py gonderim-paketi $ARGUMENTS` çalıştır. Hata verirse ya da `zaten_gonderildi` true ise
   nedenini yazıp DUR (yeniden gönderme).
2. Paket `tekil` ise: `yanit_id` doluysa `outlook_create_reply_draft` (`messageId` = `yanit_id`, `body` = `body_html`,
   `bodyType` = `"html"`) ve ardından dönen taslak kimliğiyle `outlook_send_draft`; `yanit_id` boşsa `outlook_send_mail`
   (`to` = [`to`], `subject`, `body` = `body_html`, `bodyType` = `"html"`).
   Değilse `bcc_parcalari` içindeki her parça için `outlook_send_mail`: `to` = [paketteki `to`], `bcc` = parça,
   `subject`, `body` = `body_html`, `bodyType` = `"html"`. `to` boşsa DUR ve "config.json'da universite_adresi yok" yaz.
   Bir çağrı başarısız olursa DUR.
3. `python tools/veri.py gonderildi-kaydet $ARGUMENTS <giden alıcı sayısı> outlook` (yarım kaldıysa sona `eksik`).
4. Tek satır sonuç yaz: kaç öğrenciye hangi adresten gittiği.
