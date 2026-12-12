# Back up the things worth taking to Linux. Read and copy only; nothing is deleted.
param([string]$Dest = "$env:USERPROFILE\Desktop\linux-migration-backup")

New-Item -ItemType Directory -Force "$Dest\icc", "$Dest\info" | Out-Null

# 1. Factory calibration ICC profiles (GameVisual) + the ICC profile currently used by Windows
Copy-Item "C:\ProgramData\ASUS\GameVisual\*.icm" "$Dest\icc" -ErrorAction SilentlyContinue
Copy-Item "C:\Windows\System32\spool\drivers\color\GA403WM*.icm" "$Dest\icc" -ErrorAction SilentlyContinue

# 2. Hardware information (for configuring Linux)
Get-PnpDevice -PresentOnly | Where-Object Class -in 'Camera','Biometric','Image','MEDIA','Monitor','Display' |
    Select-Object Class, FriendlyName, InstanceId | Format-Table -AutoSize | Out-String -Width 300 |
    Set-Content "$Dest\info\devices.txt"
Get-AppxPackage *Dolby* | Select-Object Name, Version | Out-String | Set-Content "$Dest\info\dolby-apps.txt"

# 3. Reminder of the manual steps
@"
STILL TO DO BY HAND:
- Save the BitLocker recovery key: manage-bde -protectors -get C:   (or https://account.microsoft.com/devices/recoverykey)
- Measure the Dolby response ON/OFF for each mode (see dolby-capture/ and the measurement plan in docs/)
- Note down the Dolby / GameVisual modes you normally use
"@ | Set-Content "$Dest\info\TODO.txt"

Write-Host "Backed up to $Dest"
Get-ChildItem $Dest -Recurse | Select-Object FullName
