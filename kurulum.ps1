# Posta asistanı - Windows kurulum betiği
# Çalıştırma: proje klasöründe PowerShell açın ve şunu yazın:
#   powershell -ExecutionPolicy Bypass -File .\kurulum.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function Adim($m) { Write-Host "`n== $m" -ForegroundColor Cyan }
function Tamam($m) { Write-Host "   OK  $m" -ForegroundColor Green }
function Uyari($m) { Write-Host "   !!  $m" -ForegroundColor Yellow }

Adim "0/6 Ajan dosyaları (.claude klasörü)"
if (Test-Path claude-ayarlari) {
    New-Item -ItemType Directory -Force -Path .claude | Out-Null
    Copy-Item -Path claude-ayarlari\* -Destination .claude -Recurse -Force
    Tamam "5 ajan ve orkestrasyon komutları .claude klasörüne kopyalandı"
} elseif (Test-Path .claude\agents) { Tamam ".claude klasörü zaten hazır" }
else { Uyari "claude-ayarlari klasörü bulunamadı"; exit 1 }

Adim "1/6 Python kontrolü"
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py -or (& python --version 2>&1) -notmatch "Python 3\.(9|1\d)") {
    Uyari "Python 3.9+ bulunamadı. https://www.python.org/downloads/ adresinden kurun ve kurulumda 'Add python.exe to PATH' kutusunu işaretleyin. Sonra bu betiği yeniden çalıştırın."
    exit 1
}
Tamam (& python --version)

Adim "2/6 Python paketleri"
Tamam "Ek paket gerekmiyor (yalnızca Python'un kendi kütüphaneleri)"

Adim "3/6 Git for Windows kontrolü (Claude Code'un komut çalıştırması için önerilir)"
if (Get-Command git -ErrorAction SilentlyContinue) { Tamam (& git --version) }
else { Uyari "Git for Windows yok. https://git-scm.com/downloads/win adresinden kurun, sonra bu betiği yeniden çalıştırın." }

Adim "4/6 Claude Code kontrolü"
if (Get-Command claude -ErrorAction SilentlyContinue) { Tamam ("Claude Code " + (& claude --version)) }
else {
    Uyari "Claude Code yok. Kuruluyor (resmi kurulum komutu)..."
    Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression
    Uyari "Kurulum bitti. YENİ bir PowerShell penceresi açıp 'claude' yazın ve claude.ai hesabınızla giriş yapın. Sonra bu betiği yeniden çalıştırın."
    exit 0
}

Adim "5/6 Ayar dosyası (config.json)"
if (-not (Test-Path config.json)) {
    Copy-Item config.example.json config.json
    Uyari "config.json oluşturuldu. Not Defteri'nde universite_adresi, ad ve imza alanlarını doldurup kaydedin."
    Start-Process notepad.exe config.json -Wait
}
$cfg = Get-Content config.json -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not $cfg.universite_adresi -or $cfg.universite_adresi -like "ad.soyad*") { Uyari "config.json içinde universite_adresi doldurulmamış. Doldurup betiği yeniden çalıştırın."; exit 1 }
Tamam "config.json hazır"

Adim "6/6 Bağlantı kontrolü ve masaüstü kısayolu"
New-Item -ItemType Directory -Force -Path data | Out-Null
Tamam "E-postalar claude.ai'deki Microsoft 365 bağlantısıyla okunup gönderilecek."
Uyari "claude.ai -> Ayarlar -> Bağlayıcılar'da Microsoft 365'in bu hesapla bağlı olduğundan emin olun (Claude Code'da /mcp ile görünür)."

$masaustu = [Environment]::GetFolderPath("Desktop")
$ws = New-Object -ComObject WScript.Shell
$kisayol = $ws.CreateShortcut((Join-Path $masaustu "Posta Asistani.lnk"))
$kisayol.TargetPath = (Join-Path $PSScriptRoot "pano.bat")
$kisayol.WorkingDirectory = $PSScriptRoot
$kisayol.IconLocation = "shell32.dll,156"
$kisayol.WindowStyle = 7
$kisayol.Save()
Tamam "Masaüstüne 'Posta Asistani' kısayolu eklendi"

Write-Host "`nSON ADIM: bu pencerede 'claude' yazin, 'Bu klasore guveniyor musunuz?' sorusuna Evet deyin ve '/sabah-raporu' ile ilk raporu deneyin." -ForegroundColor Yellow
Write-Host "`nKurulum tamam. Sabah raporunu zamanlamak için:  powershell -ExecutionPolicy Bypass -File .\sabah-gorevi-kur.ps1" -ForegroundColor Green
Write-Host "Panoyu açmak için masaüstündeki 'Posta Asistani' kısayoluna çift tıklayın." -ForegroundColor Green
