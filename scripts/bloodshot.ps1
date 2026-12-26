# Build one Bloodshot film and render it to out\<scene>_bloodshot.mp4, or a few stills:
#   scripts\bloodshot.ps1 s3_wrecker
#   scripts\bloodshot.ps1 s3_wrecker -Stills f0,f30,f75
param([Parameter(Mandatory)][string]$Scene, [string[]]$Stills = @())
. "$PSScriptRoot\config.ps1"
. Use-Bloodshot
"built in $(Build-Film $Scene) s"
$job = if ($Stills) { "--stills `"$Out\stills\$Scene`" --at $($Stills -join ',')" } else { "-o `"$Out\${Scene}_bloodshot.mp4`" --no-verify --crf 14" }
Push-Location $BloodshotDir
cmd /c "target\$Scene.exe $job --no-audio > `"$Logs\${Scene}_bloodshot.log`" 2>&1"
$code = $LASTEXITCODE
Pop-Location
Get-Content "$Logs\${Scene}_bloodshot.log" | Select-Object -Last 4
exit $code
