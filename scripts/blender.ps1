# Render one Blender film to out\<scene>_blender.mp4, a few stills, or save it as a .blend:
#   scripts\blender.ps1 s5_jewel
#   scripts\blender.ps1 s5_jewel -Stills 0,30,60
#   scripts\blender.ps1 s5_jewel -SaveBlend
param([Parameter(Mandatory)][string]$Scene, [int[]]$Stills = @(), [switch]$SaveBlend)
. "$PSScriptRoot\config.ps1"
$options = "--out `"$Out`" --cache `"$Out\fire_cache`""
if ($Stills) { New-Item -ItemType Directory -Force "$Out\stills" | Out-Null; $options = "--out `"$Out\stills`" --cache `"$Out\fire_cache`" --stills $($Stills -join ',')" }
if ($SaveBlend) { New-Item -ItemType Directory -Force "$Root\blender\blend" | Out-Null; $options += " --blend `"$Root\blender\blend\$Scene.blend`"" }
$line = "-b --factory-startup --python-exit-code 3 -P `"$Root\blender\$Scene.py`" -- $options"
$run = Start-Process $Blender $line -NoNewWindow -Wait -PassThru -RedirectStandardOutput "$Logs\${Scene}_blender.log" -RedirectStandardError "$Logs\${Scene}_blender.err"
Select-String "$Logs\${Scene}_blender.log" -Pattern '^STATS|^MARK' | ForEach-Object { $_.Line }
if ($run.ExitCode) { Get-Content "$Logs\${Scene}_blender.err" | Select-Object -Last 20 }
exit $run.ExitCode
