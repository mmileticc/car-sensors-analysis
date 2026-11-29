# Proverava Docker sliku servisa: build, pokretanje sa limitom od 512 MB (kao besplatni plan), pravi zahtevi.
# Pokretanje iz foldera projekta:  powershell -ExecutionPolicy Bypass -File .\docker_check.ps1
param([string]$Session = "..\CarSensorsDataRecorded\2026-11-25_13-31-23")
$ErrorActionPreference = "Continue"
$Name = "carsensors-check"; $Port = 8099; $Token = "testtoken"
$Log = Join-Path $PSScriptRoot "output\docker_check.log"
New-Item -ItemType Directory -Force (Split-Path $Log) | Out-Null
"" | Set-Content $Log
function Say($m) { Write-Host $m; Add-Content $Log $m }
function Check($ok, $what) { if ($ok) { Say "PASS  $what" } else { Say "FAIL  $what"; $script:failed = $true } }
$failed = $false

Say "== docker version"
Say ((docker version --format "client {{.Client.Version}} / server {{.Server.Version}}" 2>&1) -join " ")

Say "== build"
docker build -t $Name $PSScriptRoot 2>&1 | Select-Object -Last 8 | ForEach-Object { Say $_ }
Check ($LASTEXITCODE -eq 0) "docker build"
if ($LASTEXITCODE -ne 0) { Say "Build nije uspeo, prekidam."; exit 1 }

docker rm -f $Name 2>&1 | Out-Null
Say "== run (limit memorije 512 MB, token postavljen)"
docker run -d --name $Name -p "${Port}:8000" -e API_TOKEN=$Token --memory 512m --memory-swap 512m $Name | Out-Null
$up = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    $h = curl.exe -s "http://localhost:$Port/health"
    if ($h -match '"ok"') { $up = $true; break }
}
Check $up "/health odgovara ($h)"
if (-not $up) { docker logs $Name 2>&1 | Select-Object -Last 20 | ForEach-Object { Say $_ }; docker rm -f $Name | Out-Null; exit 1 }

$uid = (docker exec $Name id -u).Trim()
Check ($uid -ne "0") "proces ne radi kao root (uid $uid)"

$code = curl.exe -s -o NUL -w "%{http_code}" -X POST "http://localhost:$Port/analyze"
Check ($code -eq "401") "bez tokena -> 401 (dobio $code)"

$zip = Join-Path $env:TEMP "carsensors_check.zip"
Remove-Item $zip -ErrorAction SilentlyContinue
Compress-Archive -Path $Session -DestinationPath $zip -Force
Say ("zip sesije: {0:N1} MB" -f ((Get-Item $zip).Length / 1MB))

$bad = Join-Path $env:TEMP "carsensors_bad.zip"
"nije zip" | Set-Content $bad
$code = curl.exe -s -o NUL -w "%{http_code}" -H "X-Token: $Token" -F "file=@$bad" "http://localhost:$Port/analyze"
Check ($code -eq "422") "pogresan fajl -> 422 (dobio $code)"

for ($run = 1; $run -le 3; $run++) {
    $out = Join-Path $env:TEMP "carsensors_report_$run.html"
    $r = curl.exe -s -o $out -w "%{http_code} %{time_total}" -H "X-Token: $Token" -F "file=@$zip" "http://localhost:$Port/analyze"
    $code, $sec = $r -split " "
    $images = if (Test-Path $out) { ([regex]::Matches((Get-Content $out -Raw), "data:image/png")).Count } else { 0 }
    Check (($code -eq "200") -and ($images -ge 5)) "analiza $run -> $code za $sec s, slika u izvestaju: $images"
    if ($code -ne "200" -and (Test-Path $out)) { Say ("      odgovor servera: " + (Get-Content $out -Raw).Substring(0, [Math]::Min(300, (Get-Item $out).Length))) }
    $mem = docker stats --no-stream --format "{{.MemUsage}}" $Name
    Say "      memorija kontejnera: $mem"
}
$oom = (docker inspect $Name --format "{{.State.OOMKilled}}").Trim()
Check ($oom -eq "false") "kontejner nije ubijen zbog memorije (OOMKilled=$oom)"
$health = curl.exe -s "http://localhost:$Port/health"
Check ($health -match '"ok"') "servis i dalje radi posle analiza"

Say "== poslednje linije loga servisa"
docker logs $Name 2>&1 | Select-Object -Last 8 | ForEach-Object { Say $_ }
docker rm -f $Name | Out-Null
Say ""
if ($failed) { Say "REZULTAT: ima gresaka (FAIL iznad)" } else { Say "REZULTAT: sve provere prosle" }
Say "Izvestaj poslednje analize: $out"
