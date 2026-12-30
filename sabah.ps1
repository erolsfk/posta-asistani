# Sabah raporu: Windows Görev Zamanlayıcı her sabah bunu çalıştırır.
# Elle denemek için: powershell -ExecutionPolicy Bypass -File .\sabah.ps1
Set-Location $PSScriptRoot
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
New-Item -ItemType Directory -Force -Path data\loglar | Out-Null
$log = "data\loglar\sabah-$(Get-Date -Format 'yyyy-MM-dd-HHmm').log"

"=== Sabah raporu $(Get-Date) ===" | Out-File $log -Encoding utf8
& claude -p "/sabah-raporu 1 zamanlanmis" --model sonnet `
    --permission-mode acceptEdits `
    --allowedTools "Bash(python tools/veri.py *),PowerShell(python tools/veri.py *),Bash(python tools\veri.py *),PowerShell(python tools\veri.py *),Bash(python3 tools/veri.py *),Bash(py tools/veri.py *),PowerShell(python3 tools/veri.py *),PowerShell(py tools/veri.py *),Read(./**),Edit(./data/is/**),mcp__claude_ai_Microsoft_365__outlook_email_search,mcp__claude_ai_Microsoft_365__read_resource" `
    --permission-prompts none 2>&1 | Out-File $log -Append -Encoding utf8
$kod = $LASTEXITCODE
# Güvenlik ağı: analiz hazır ama panoya işlenmemişse burada işle
& python tools\veri.py uygula-bekleyen zamanlanmis 2>&1 | Out-File $log -Append -Encoding utf8
"=== Bitti, çıkış kodu $kod ===" | Out-File $log -Append -Encoding utf8

# Bitince Windows bildirimi göster (başarısız olursa önemli değil)
try {
    $ozet = (& python tools\veri.py ozet) -join " "
    Add-Type -AssemblyName System.Windows.Forms
    $n = New-Object System.Windows.Forms.NotifyIcon
    $n.Icon = [System.Drawing.SystemIcons]::Information
    $n.BalloonTipTitle = "Posta asistanı: sabah raporu hazır"
    $n.BalloonTipText = $ozet.Substring(0, [Math]::Min(250, $ozet.Length))
    $n.Visible = $true
    $n.ShowBalloonTip(10000)
    Start-Sleep -Seconds 10
    $n.Dispose()
} catch {}
