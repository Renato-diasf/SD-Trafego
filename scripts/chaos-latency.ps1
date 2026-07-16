param(
    [string]$Container = "sd-chaos-proxy",
    [string]$Delay = "400",
    [string]$Jitter = "120",
    [string]$Loss = "5%"
)

$delayMs = [double]($Delay -replace "ms","")
$jitterMs = [double]($Jitter -replace "ms","")
$lossPercent = [double]($Loss -replace "%","")
$json = ConvertTo-Json @{
    delay_ms = $delayMs
    jitter_ms = $jitterMs
    loss_percent = $lossPercent
} -Compress
$encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
docker exec $Container sh -lc "printf '%s' '$encoded' | base64 -d > /chaos/config.json"
Write-Host "Chaos aplicado em ${Container}: delay=${delayMs}ms jitter=${jitterMs}ms loss=${lossPercent}%"
