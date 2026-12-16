# Her sabah 07:43'te sabah raporunu çalıştıran Windows zamanlanmış görevini kurar.
# Çalıştırma: powershell -ExecutionPolicy Bypass -File .\sabah-gorevi-kur.ps1 [-Saat 07:43]
param([string]$Saat = "07:43")
$ErrorActionPreference = "Stop"
$betik = Join-Path $PSScriptRoot "sabah.ps1"
$eylem = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$betik`"" -WorkingDirectory $PSScriptRoot
$tetik = New-ScheduledTaskTrigger -Daily -At $Saat
# Laptop o saatte kapalıysa açıldığında çalışır
$ayar = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName "PostaAsistani-Sabah" -Action $eylem -Trigger $tetik -Settings $ayar `
    -Description "Posta asistanı: Outlook e-postalarını çeker, analiz eder, günlük raporu hazırlar." -Force | Out-Null
Write-Host "Zamanlanmış görev kuruldu: her gün $Saat (PostaAsistani-Sabah)." -ForegroundColor Green
Write-Host "Kaldırmak için: Unregister-ScheduledTask -TaskName PostaAsistani-Sabah"
