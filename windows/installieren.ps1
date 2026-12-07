# Exif auslesen - Installation unter Windows 10/11
# Richtet Python und ExifTool NUR im Programmordner ein (keine Administratorrechte noetig).
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Dir    = Split-Path -Parent $PSScriptRoot
$Tools  = Join-Path $Dir "tools"
$Vendor = Join-Path $Dir "vendor\exiftool"
$Version = ([regex]::Match((Get-Content (Join-Path $Dir "exif_auslesen\__init__.py") -Raw), '__version__ = "([^"]+)"')).Groups[1].Value

# Python liegt direkt im Programmordner (tools\python\cpython-3.12...); keine virtuelle Umgebung. So funktioniert das
# Programm auch auf exFAT-Platten und unabhaengig vom Laufwerksbuchstaben.
function Finde-Python {
  $basis = Join-Path $Tools "python"
  if (-not (Test-Path $basis)) { return $null }
  $d = Get-ChildItem -LiteralPath $basis -Directory -Filter "cpython-3.12*" -ErrorAction SilentlyContinue |
       Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -and (Test-Path (Join-Path $_.FullName "python.exe")) } |
       Sort-Object Name -Descending | Select-Object -First 1
  if ($d) { return (Join-Path $d.FullName "python.exe") }
  return $null
}
function Gruen($t) { Write-Host $t -ForegroundColor Green }
function Gelb($t)  { Write-Host $t -ForegroundColor Yellow }
function Rot($t)   { Write-Host $t -ForegroundColor Red }
function Ende($code) { Write-Host ""; Read-Host "Enter zum Schliessen" | Out-Null; exit $code }

Write-Host ""
Write-Host "Exif auslesen $Version - Installation fuer Windows" -ForegroundColor Cyan
Write-Host "Programmordner: $Dir"
Write-Host ""
if ($Dir -match "\\Downloads\\") { Gelb "Hinweis: Der Programmordner liegt in 'Downloads'. Besser in den Benutzerordner verschieben." }
try { Get-ChildItem -LiteralPath $Dir -Recurse -File | Unblock-File } catch {}
New-Item -ItemType Directory -Force -Path $Tools | Out-Null

# ------------------------------------------------------------------ uv
$uv = @((Join-Path $Tools "uv.exe"), (Join-Path $Tools "bin\uv.exe")) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $uv) {
  Write-Host "-> Lade Installationshelfer 'uv' (Astral) ..."
  try {
    $zip = Join-Path $env:TEMP "uv-exif.zip"
    Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" -OutFile $zip
    Expand-Archive -LiteralPath $zip -DestinationPath $Tools -Force
    Remove-Item $zip -Force
  } catch {
    Gelb "Direkter Download fehlgeschlagen - versuche das Installationsskript von astral.sh ..."
    $env:UV_INSTALL_DIR = $Tools; $env:UV_NO_MODIFY_PATH = "1"; $env:INSTALLER_NO_MODIFY_PATH = "1"
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
  }
  $uv = @((Join-Path $Tools "uv.exe"), (Join-Path $Tools "bin\uv.exe")) | Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $uv) { Rot "uv konnte nicht installiert werden (Internetverbindung?)."; Ende 1 }
}

# ------------------------------------------------------------------ Python
$env:UV_PYTHON_INSTALL_DIR = Join-Path $Tools "python"
$env:UV_PYTHON_INSTALL_BIN = "0"        # keine Python-Verknuepfungen im Benutzerprofil
$env:UV_PYTHON_INSTALL_REGISTRY = "0"   # keine Eintraege in der Windows-Registry
Write-Host "-> Installiere Python 3.12 (eigenstaendig im Programmordner) ..."
& $uv python install 3.12
$rc = $LASTEXITCODE
$Py = Finde-Python
if (-not $Py) { Rot "Python-Installation fehlgeschlagen."; Ende 1 }
if ($rc -ne 0) {
  # Haeufig auf externen Platten mit exFAT: Python ist fertig eingerichtet, nur die zusaetzliche
  # Verzeichnis-Verknuepfung (Junction) kann dort nicht angelegt werden. Sie wird nicht gebraucht.
  Gelb "Hinweis: Eine Verzeichnis-Verknuepfung liess sich auf diesem Laufwerk nicht anlegen (z. B. exFAT). Das ist unkritisch."
}
Gruen "Python: $Py"

# ------------------------------------------------------------------ ExifTool
if (-not (Test-Path (Join-Path $Vendor "exiftool.exe"))) {
  Write-Host "-> Lade ExifTool fuer Windows ..."
  $ok = $false
  $curl = Join-Path $env:SystemRoot "System32\curl.exe"
  function Lade($Url, $Ziel) {
    # curl.exe (ab Windows 10 eingebaut) ist schneller und robuster; sonst PowerShell
    if (Test-Path $curl) {
      & $curl --fail --location --silent --show-error --retry 2 --connect-timeout 20 --max-time 900 -A "Wget" -o $Ziel $Url
      return ($LASTEXITCODE -eq 0 -and (Test-Path $Ziel) -and (Get-Item $Ziel).Length -gt 1000000)
    }
    try {
      Invoke-WebRequest -UseBasicParsing -UserAgent "Wget" -TimeoutSec 900 -Uri $Url -OutFile $Ziel
      return ((Test-Path $Ziel) -and (Get-Item $Ziel).Length -gt 1000000)
    } catch { Write-Host "     $($_.Exception.Message)"; return $false }
  }
  # aktuelle Version: von exiftool.org, sonst aus der Dateiliste bei SourceForge
  $ver = $null
  try { $ver = (Invoke-WebRequest -UseBasicParsing -TimeoutSec 30 -Uri "https://exiftool.org/ver.txt").Content.Trim() } catch {}
  if (-not $ver) {
    try {
      $liste = (Invoke-WebRequest -UseBasicParsing -TimeoutSec 30 -UserAgent "Wget" -Uri "https://sourceforge.net/projects/exiftool/files/").Content
      $ver = ([regex]::Matches($liste, 'exiftool-(\d+\.\d+)_64\.zip') | ForEach-Object { [version]$_.Groups[1].Value } | Sort-Object -Descending | Select-Object -First 1).ToString()
    } catch {}
  }
  if ($ver) {
    Write-Host "   Version $ver"
    $quellen = @("https://exiftool.org/exiftool-$($ver)_64.zip",
                 "https://sourceforge.net/projects/exiftool/files/exiftool-$($ver)_64.zip/download",
                 "https://downloads.sourceforge.net/project/exiftool/exiftool-$($ver)_64.zip")
    $zip = Join-Path $env:TEMP "exiftool-fotoarchiv.zip"
    $tmp = Join-Path $env:TEMP "exiftool-fotoarchiv"
    $n = 0
    foreach ($q in $quellen) {
      $n++
      Write-Host "   Quelle $n von $($quellen.Count): $q"
      Remove-Item $zip -Force -ErrorAction SilentlyContinue
      if (-not (Lade $q $zip)) { Gelb "   nicht erreichbar - versuche die naechste Quelle"; continue }
      try {
        if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
        Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force
        $exe = Get-ChildItem -LiteralPath $tmp -Recurse -Filter "exiftool*.exe" | Select-Object -First 1
        if ($exe) {
          New-Item -ItemType Directory -Force -Path $Vendor | Out-Null
          Copy-Item -Path (Join-Path $exe.DirectoryName "*") -Destination $Vendor -Recurse -Force
          Rename-Item -LiteralPath (Join-Path $Vendor $exe.Name) -NewName "exiftool.exe" -Force
          $ok = $true
        }
      } catch { Gelb "   Archiv fehlerhaft: $($_.Exception.Message)" }
      Remove-Item $zip -Force -ErrorAction SilentlyContinue
      Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
      if ($ok) { break }
    }
  } else { Gelb "ExifTool-Version konnte nicht ermittelt werden (Internetverbindung?)." }
  if ($ok) { Gruen "ExifTool installiert." } else {
    Rot "ExifTool konnte nicht installiert werden."
    Write-Host "Abhilfe: Installation spaeter erneut starten - oder von https://exiftool.org das 'Windows Executable' (64-bit, ZIP) laden,"
    Write-Host "entpacken und den Inhalt nach $Vendor kopieren; 'exiftool(-k).exe' in 'exiftool.exe' umbenennen."
  }
}

# ------------------------------------------------------------------ Verknuepfung
$a = Read-Host "Verknuepfung auf dem Desktop anlegen? [J/n]"
if ($a -notmatch "^[nN]") {
  try {
    $ws = New-Object -ComObject WScript.Shell
    $lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "Exif auslesen.lnk"))
    $lnk.TargetPath = $env:ComSpec
    $lnk.Arguments = '/c "' + (Join-Path $Dir "Exif auslesen (Windows).bat") + '"'
    $lnk.WorkingDirectory = $Dir
    $lnk.Description = "Exif auslesen $Version"
    $lnk.Save()
    Gruen "Verknuepfung angelegt: Exif auslesen"
  } catch { Gelb "Verknuepfung konnte nicht angelegt werden: $_" }
}

# ------------------------------------------------------------------ Selbsttest
Write-Host ""
$env:PYTHONUTF8 = "1"
Push-Location $Dir
& $Py -m exif_auslesen selbsttest
$rc = $LASTEXITCODE
Pop-Location
if ($rc -eq 0) {
  New-Item -ItemType File -Force -Path (Join-Path $Dir ".installiert") | Out-Null
  Gruen "Installation erfolgreich abgeschlossen."
  Write-Host "Starten: Doppelklick auf 'Exif auslesen (Windows).bat' oder die Desktop-Verknuepfung."
  Ende 0
} else {
  Rot "Selbsttest mit Fehlern - Details siehe oben."
  Ende 1
}
