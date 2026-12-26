# Render every scene in both tools, one after another, and log time, memory and power (NVIDIA cards).
#   scripts\benchmark.ps1
#   scripts\benchmark.ps1 -Only s1_blackhole,s6_type
# Adds one JSON line per run to out\benchmark.jsonl. Keep the PC idle while it runs.
param([string[]]$Only = @())
. "$PSScriptRoot\config.ps1"
. Use-Bloodshot
function Measure-Run($exe, $line, $dir, $log) {
    $start = Get-Date
    $run = Start-Process $exe $line -WorkingDirectory $dir -NoNewWindow -PassThru -RedirectStandardOutput "$log.log" -RedirectStandardError "$log.err"
    $null = $run.Handle
    $ram = 0; $vram = 0; $watts = @(); $util = @()
    while (-not $run.HasExited) {
        try { $run.Refresh(); $ram = [Math]::Max($ram, $run.WorkingSet64) } catch { }
        $gpu = (nvidia-smi --query-gpu=memory.used,power.draw,utilization.gpu --format=csv,noheader,nounits) -split ','
        $vram = [Math]::Max($vram, [double]$gpu[0]); $watts += [double]$gpu[1]; $util += [double]$gpu[2]
        Start-Sleep -Milliseconds 200
    }
    [ordered]@{
        render_s = [Math]::Round(((Get-Date) - $start).TotalSeconds, 2); exit = $run.ExitCode
        peak_ram_mb = [Math]::Round($ram / 1MB); peak_vram_mb = $vram
        avg_gpu_watts = [Math]::Round(($watts | Measure-Object -Average).Average)
        avg_gpu_util_percent = [Math]::Round(($util | Measure-Object -Average).Average)
    }
}
function Write-Result($scene, $tool, $compile, $result) {
    $row = [ordered]@{ scene = $scene; tool = $tool; compile_s = $compile } + $result
    $json = $row | ConvertTo-Json -Compress
    Add-Content "$Out\benchmark.jsonl" $json
    $json
}
foreach ($scene in $(if ($Only) { $Only } else { $Scenes })) {
    $compile = Build-Film $scene
    $exe = Join-Path $BloodshotDir "target\$scene.exe"
    Write-Result $scene 'bloodshot' $compile (Measure-Run $exe "-o `"$Out\${scene}_bloodshot.mp4`" --no-audio --no-verify --crf 14" $BloodshotDir "$Logs\${scene}_bloodshot")
    $line = "-b --factory-startup --python-exit-code 3 -P `"$Root\blender\$scene.py`" -- --out `"$Out`" --cache `"$Out\fire_cache`""
    Write-Result $scene 'blender' 0 (Measure-Run $Blender $line $Root "$Logs\${scene}_blender")
}
