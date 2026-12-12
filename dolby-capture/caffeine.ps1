# Keep the display and system awake (like Caffeine). Stop it by killing the process. Exits by itself after $Hours hours.
param([double]$Hours = 3)
Add-Type -Namespace W -Name P -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
# ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
[W.P]::SetThreadExecutionState(0x80000003) | Out-Null
"caffeine on, pid $PID, until $((Get-Date).AddHours($Hours))"
$end = (Get-Date).AddHours($Hours)
while ((Get-Date) -lt $end) { [W.P]::SetThreadExecutionState(0x80000003) | Out-Null; Start-Sleep 30 }
[W.P]::SetThreadExecutionState(0x80000000) | Out-Null
