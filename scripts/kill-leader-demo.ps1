$leaderLine = docker compose logs --tail 80 actuator-1 actuator-2 actuator-3 actuator-4 | Select-String "lider=actuator-" | Select-Object -Last 1
if (-not $leaderLine) {
    Write-Host "Nao encontrei lider nos logs ainda. Aguarde alguns segundos e rode novamente."
    exit 1
}

if ($leaderLine -match "lider=actuator-(\d)") {
    $leader = $Matches[1]
    docker kill "sd-actuator-$leader"
    Write-Host "Lider sd-actuator-$leader morto. Observe a reeleicao com: docker compose logs -f actuator-1 actuator-2 actuator-3 actuator-4"
}
