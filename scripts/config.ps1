# Where the tools are. Set the environment variables, or edit the defaults here.
$Root = Split-Path -Parent $PSScriptRoot
$BloodshotDir = if ($env:BLOODSHOT_DIR) { $env:BLOODSHOT_DIR } else { Join-Path (Split-Path -Parent $Root) 'bloodshot' }
$Blender = if ($env:BLENDER) { $env:BLENDER } else { 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' }
$Scenes = 's1_blackhole', 's2_life', 's3_wrecker', 's4_fireball', 's5_jewel', 's6_type'
$Out = Join-Path $Root 'out'
$Logs = Join-Path $Root 'logs'
New-Item -ItemType Directory -Force $Out, $Logs | Out-Null

function Use-Bloodshot {
    $setup = Join-Path $BloodshotDir 'target\win\env.ps1'
    if (-not (Test-Path $setup)) { throw "Bloodshot is not set up in $BloodshotDir. See the README." }
    . $setup
    if (-not (Get-Command glslc -ErrorAction SilentlyContinue)) { Write-Warning 'glslc is not on PATH: s1_blackhole will fail.' }
}

function Build-Film([string]$Scene) {
    # The comment at the end makes the compiler do the whole job again, so its time is comparable.
    $source = Get-Content (Join-Path $Root "bloodshot\$Scene.blood") -Raw
    $target = Join-Path $BloodshotDir "src\examples\flagship\$Scene.blood"
    Set-Content -Path $target -Value ($source.TrimEnd() + "`n// build $(Get-Date -Format o)`n") -Encoding ascii -NoNewline
    $start = Get-Date
    Push-Location $BloodshotDir
    cmd /c "scripts\bloodshot.cmd build $Scene > `"$Logs\${Scene}_build.log`" 2>&1"
    $code = $LASTEXITCODE
    Pop-Location
    if ($code) { Get-Content "$Logs\${Scene}_build.log" | Select-Object -First 40; throw "$Scene did not build" }
    [Math]::Round(((Get-Date) - $start).TotalSeconds, 2)
}
