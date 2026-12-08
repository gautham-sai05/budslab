# BudsLab desktop - Windows launcher (PowerShell). Pair the buds in Windows first.
# NOTE: the Windows RFCOMM transport is a scaffold (transport/windows.py) - untested.
param([string]$Mac = $env:BUDSLAB_MAC)
if (-not $Mac) { $Mac = "88:92:CC:EF:90:33" }
Set-Location $PSScriptRoot
python -I tray.py --mac $Mac
