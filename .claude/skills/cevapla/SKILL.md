---
name: cevapla
description: Gruba girmemiş tek bir e-postaya cevap hazırlar - e-postayı bulur, tek kişilik cevap akışını başlatır (plan, metin, taslak ya da onaylı gönderim).
argument-hint: "[gönderen, konu ya da e-posta kimliği]"
disable-model-invocation: true
allowed-tools: Bash(python tools/veri.py *) PowerShell(python tools/veri.py *)
---

Aranan: $ARGUMENTS

1. `$ARGUMENTS` `m-` ile başlıyorsa e-posta kimliğidir. Değilse `python tools/veri.py mail-bul $ARGUMENTS` ile ara.
   Birden fazla sonuç varsa tarih, gönderen ve konuyla listele ve hangisi olduğunu sor. Hiç sonuç yoksa söyle ve DUR.
2. `python tools/veri.py tekil-grup <mail-id>` çalıştır; çıktısı grup anahtarıdır (`g-tek-...`).
3. Bu grup anahtarıyla `/grup-cevapla` adımlarını uygula: **cevap-planlayici** → hocaya sorular → **cevap-yazari** →
   kullanıcıya "Outlook'ta yanıt taslağı" mı yoksa "doğrudan gönder" mi istediğini sor. Gönderimde `/gonder` adımlarını
   uygula (metni ve alıcıyı göster, açık "evet gönder" onayı al).
