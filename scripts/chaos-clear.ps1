param([string]$Container = "sd-chaos-proxy")

$json = '{"delay_ms":0,"jitter_ms":0,"loss_percent":0}'
$encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
docker exec $Container sh -lc "printf '%s' '$encoded' | base64 -d > /chaos/config.json"
Write-Host "Chaos removido de $Container"
