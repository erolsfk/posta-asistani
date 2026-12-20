---
name: sabah-raporu
description: Outlook'tan (Microsoft 365 bağlantısı) son e-postaları çeker, analiz ettirir ve günlük raporu panoya işler. Her sabah zamanlanmış görevle ya da panodaki düğmeyle çalışır.
argument-hint: "[gun-sayisi] [kaynak]"
disable-model-invocation: true
allowed-tools: Bash(python tools/veri.py *) PowerShell(python tools/veri.py *) mcp__claude_ai_Microsoft_365__outlook_email_search mcp__claude_ai_Microsoft_365__read_resource
---

Sabah raporu orkestrasyonunu çalıştır. Argümanlar: $ARGUMENTS (ilki gün sayısı, ikincisi kaynak; gün boşsa ayarlardaki değer, kaynak boşsa `elle`).

1. **toplayici** ajanını çağır: e-postaları çeksin. Gün sayısı verildiyse ona açıkça "gün sayısı: <sayı>" de
   (ajan `okuma-ayari --gun <sayı>` kullanır). Dönen dosya yolunu al.
   Toplayıcı "ulaşılamadı", "kurulamadı" ya da "Toplayıcı hatası" derse bu mesajı aynen döndür ve DUR.
   0 e-posta geldiyse "Yeni e-posta yok." de ve DUR.
2. **analiz** ajanını çağır: ona dosya yolunu ve kaynağı (`zamanlanmis`, `panel` ya da `elle`) ver.
3. `python tools/veri.py ozet` çalıştır ve sonucu 5-6 satırlık Türkçe bir özet olarak döndür:
   rapor başlığı, e-posta sayısı, en kalabalık 3 soru grubu, bugün ya da gecikmiş aksiyonlar.

E-posta gönderme. Sıra dışı bir şey olursa durup ne olduğunu söyle.
