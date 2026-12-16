---
name: cevap-yaz
description: Panodaki "Taslağı yaz" düğmesi için - hocanın cevaplarıyla bir grubun toplu e-posta metnini yazar.
argument-hint: "[grup-anahtari]"
disable-model-invocation: true
allowed-tools: Bash(python tools/veri.py *) PowerShell(python tools/veri.py *)
---

**cevap-yazari** ajanını `$ARGUMENTS` grubu için çağır. Metin `tools/veri.py taslak-kaydet` ile panoya kaydedilmiş olmalı.
Konuyu döndür. Outlook'a taslak koyma; onu hoca panodan ayrıca yapar.
