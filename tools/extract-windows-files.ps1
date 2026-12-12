# Copy the Dolby DAX3 tuning XML and Cirrus CS35L56 amp tuning of YOUR OWN laptop to a local folder.
# These files are proprietary (Dolby / Cirrus Logic / ASUS). Keep them for personal use; do NOT commit or publish them.
# Usage: .\extract-windows-files.ps1 [-Dest <folder>]
param([string]$Dest = "$env:USERPROFILE\Desktop\linux-migration-backup")

$repo = 'C:\Windows\System32\DriverStore\FileRepository'
New-Item -ItemType Directory -Force "$Dest\dolby", "$Dest\cirrus-amp" | Out-Null

# 1. Realtek codec subsystem id, e.g. DEV_0285 / SUBSYS_10431024
$codec = Get-PnpDevice -PresentOnly | Where-Object InstanceId -match 'HDAUDIO\\FUNC_01&VEN_10EC&DEV_([0-9A-F]{4})&SUBSYS_([0-9A-F]{8})' | Select-Object -First 1
if (-not $codec) { throw 'No Realtek HD Audio codec found.' }
$null = $codec.InstanceId -match 'DEV_([0-9A-F]{4})&SUBSYS_([0-9A-F]{8})'
$dev, $sub = $Matches[1], $Matches[2]
"Codec: DEV_$dev SUBSYS_$sub"

# 2. Dolby DAX3 tuning for this codec + generic defaults
$dax = Get-ChildItem $repo -Directory -Filter 'dax3_ext_*' | Select-Object -First 1
if ($dax) {
    Get-ChildItem $dax.FullName -Filter "DEV_${dev}_SUBSYS_${sub}*.xml" | Copy-Item -Destination "$Dest\dolby"
    Get-ChildItem $dax.FullName -Filter '*Default*Atmos*.xml' | Copy-Item -Destination "$Dest\dolby"
    Get-ChildItem $dax.FullName -Filter 'Operator_Info_*.xml' | Copy-Item -Destination "$Dest\dolby"
} else { 'No dax3_ext package found (Dolby not installed?)' }

# 3. Cirrus amp firmware + tuning referenced by the INF for this machine's ACPI id
$cs = Get-ChildItem $repo -Directory -Filter 'csaudioext.inf_*' | Select-Object -First 1
if ($cs) {
    $inf = Get-Content "$($cs.FullName)\csaudioext.inf"
    $conf = ($inf | Select-String "=\s*(CONF_\d+),\s*ACPI\\VEN_CSC&DEV_[0-9A-F]+&SUBSYS_$sub" | Select-Object -First 1).Matches.Groups[1].Value
    if ($conf) {
        "Cirrus config: $conf"
        # [CONF_xxxx.NT] -> CopyFiles=<section>,<section> ; each section lists files until the next blank line / [header]
        $nt = ($inf | Select-String "^\[$conf\.NT\]").LineNumber
        $copyLine = $inf[$nt..($nt + 6)] | Where-Object { $_ -match '^\s*CopyFiles\s*=' } | Select-Object -First 1
        $sections = ($copyLine -replace '^\s*CopyFiles\s*=', '').Split(',') | ForEach-Object { $_.Trim() }
        $files = foreach ($s in $sections) {
            $i = ($inf | Select-String ("^\[" + [regex]::Escape($s) + "\]") | Select-Object -First 1).LineNumber
            while ($i -lt $inf.Count -and $inf[$i].Trim() -ne '' -and $inf[$i] -notmatch '^\[') {
                if ($inf[$i] -match '^\s*([^;\s]+\.(bin|wmfw))') { $Matches[1] }
                $i++
            }
        }
        foreach ($f in $files) { Get-ChildItem $cs.FullName -Recurse -File -Filter $f | Select-Object -First 1 | Copy-Item -Destination "$Dest\cirrus-amp" }
    } else { "SUBSYS_$sub not found in csaudioext.inf" }
}
Get-ChildItem $Dest -Recurse -File | Select-Object FullName, Length
