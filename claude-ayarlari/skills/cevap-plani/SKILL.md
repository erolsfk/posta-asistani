---
name: cevap-plani
description: Panodaki "Cevap planını öner" düğmesi için - bir grubun hiyerarşik cevap planını ve hocaya sorularını üretir.
argument-hint: "[grup-anahtari]"
disable-model-invocation: true
allowed-tools: Bash(python tools/veri.py *) PowerShell(python tools/veri.py *)
---

**cevap-planlayici** ajanını `$ARGUMENTS` grubu için çağır. Plan `tools/veri.py plan-kaydet` ile panoya kaydedilmiş olmalı.
Kısa bir Türkçe özetle bitir. Kullanıcıya soru sorma; sorular panoda gösterilecek.
