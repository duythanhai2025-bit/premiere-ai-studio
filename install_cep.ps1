$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot "cep-extension"
$dst = Join-Path $env:APPDATA "Adobe\CEP\extensions\com.antigravity.premiere.ai"

Write-Host "1. Enabling Adobe CEP PlayerDebugMode (CSXS.9 - CSXS.12)..."
for ($v = 9; $v -le 12; $v++) {
  $key = "HKCU:\Software\Adobe\CSXS.$v"
  if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
  Set-ItemProperty -Path $key -Name "PlayerDebugMode" -Value "1" -Type String
  Set-ItemProperty -Path $key -Name "LogLevel" -Value "1" -Type String
}

Write-Host "2. Syncing CEP Extension to $dst ..."
New-Item -ItemType Directory -Force -Path $dst | Out-Null
Copy-Item -Path "$src\*" -Destination $dst -Recurse -Force

Write-Host "DONE! Hay khoi dong lai Adobe Premiere Pro, sau do mo:"
Write-Host "  Window -> Extensions -> Antigravity AI Studio"
