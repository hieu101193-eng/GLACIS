# Cai 1 lan: driver PawnIO + thu vien LibreHardwareMonitor (chi lay DLL, khong chay app LHM)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$lhm  = Join-Path $here 'lhm'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Test-PawnIO {
  (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO') -or
  (Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Services\PawnIO')
}

# ---- 1. PawnIO ----
if (Test-PawnIO) {
  Write-Host 'PawnIO: da co.'
} else {
  Write-Host 'Dang cai driver PawnIO...'
  $ok = $false
  try {
    winget install -e --id namazso.PawnIO --accept-package-agreements --accept-source-agreements
    $ok = Test-PawnIO
  } catch {}
  if (-not $ok) {
    $exe = Join-Path $env:TEMP 'PawnIO_setup.exe'
    Invoke-WebRequest 'https://github.com/namazso/PawnIO.Setup/releases/download/2.2.0/PawnIO_setup.exe' -OutFile $exe
    $h = (Get-FileHash $exe -Algorithm SHA256).Hash
    if ($h -ne '1F519A22E47187F70A1379A48CA604981C4FCF694F4E65B734AAA74A9FBA3032') { throw "Sai hash PawnIO: $h" }
    Start-Process $exe -ArgumentList '-install','-silent' -Wait
  }
  if (Test-PawnIO) { Write-Host 'PawnIO: cai xong.' } else { Write-Warning 'Khong xac nhan duoc PawnIO. Cai tay tai https://pawnio.eu' }
}

# ---- 2. LibreHardwareMonitorLib ----
if (Test-Path (Join-Path $lhm 'LibreHardwareMonitorLib.dll')) {
  Write-Host 'Thu vien LHM: da co.'
} else {
  Write-Host 'Dang tai LibreHardwareMonitor 0.9.6 (chi lay thu vien)...'
  $zip = Join-Path $env:TEMP 'LibreHardwareMonitor-0.9.6.zip'
  Invoke-WebRequest 'https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases/download/v0.9.6/LibreHardwareMonitor.zip' -OutFile $zip
  $h = (Get-FileHash $zip -Algorithm SHA256).Hash
  if ($h -ne '086D9F1B5A99E643EDC2CFAAAC16051685B551E4C5AC0B32A57C58C0E529C001') { throw "Sai hash LHM: $h" }
  $tmp = Join-Path $env:TEMP 'lhm_extract'
  if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
  Expand-Archive $zip -DestinationPath $tmp
  $lib = Get-ChildItem $tmp -Recurse -Filter 'LibreHardwareMonitorLib.dll' | Select-Object -First 1
  if (-not $lib) { throw 'Khong thay LibreHardwareMonitorLib.dll trong goi tai ve.' }
  New-Item -ItemType Directory -Force $lhm | Out-Null
  Copy-Item (Join-Path $lib.DirectoryName '*') $lhm -Recurse -Force
  Get-ChildItem $lhm -Recurse | Unblock-File
  Remove-Item $tmp -Recurse -Force
  Write-Host "Thu vien LHM: xong ($lhm)."
}
