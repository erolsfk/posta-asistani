---
name: grup-cevapla
description: Bir soru grubuna baştan sona toplu cevap hazırlar - plan, hocaya sorular, metin ve Outlook taslağı ya da gönderim. Sohbet içinde etkileşimli kullanılır.
argument-hint: "[grup-anahtari]"
disable-model-invocation: true
allowed-tools: Bash(python tools/veri.py *) PowerShell(python tools/veri.py *)
---

Grup: $ARGUMENTS

Grup verilmediyse `python tools/veri.py gruplar` ile açık grupları listele ve hangisiyle başlamak istediğini sor.

1. **cevap-planlayici** ajanını çağır. Hiyerarşik planı kullanıcıya göster.
2. Planlayıcının hocaya sorduğu soruları kullanıcıya SOR ve cevaplarını bekle. Cevapları ve varsa ek notları
   şu biçimde `data/is/cevaplar-<grup>.json` dosyasına yaz:
   `{"answers":{"0":"ilk sorunun cevabı","1":"..."},"notes":"ek notlar"}`
   ve `python tools/veri.py cevap-kaydet <grup> data/is/cevaplar-<grup>.json` çalıştır.
3. **cevap-yazari** ajanını çağır. Konuyu ve metni kullanıcıya göster; değişiklik isterse metni düzeltip
   `python tools/veri.py taslak-kaydet` ile yeniden kaydet.
4. Kullanıcıya iki seçenek sun:
   - **Taslak**: Outlook Taslaklar'a koy (hoca Outlook'tan kendisi gönderir) → onaylarsa **taslak** ajanını çağır.
   - **Gönder**: doğrudan öğrencilere gönder → `/gonder` adımlarını uygula: konu, metin ve alıcıları göster,
     açık "evet gönder" onayı al, sonra `/gonder` komutunun 5-6. adımlarındaki gibi Outlook'tan gönder ve kaydet.
   Kullanıcı "gönder", "yolla" dese bile önce son hâli ve alıcıları gösterip onay iste.
