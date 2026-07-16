# SD-Trafego

Protótipo distribuído de telemetria e controle de tráfego urbano com Python, Docker Compose e RabbitMQ.

## Como rodar

```powershell
docker compose up --build
```

Painel RabbitMQ:

- URL: <http://localhost:15672>
- Login: `guest`
- Senha: `guest`

## O que o projeto demonstra

- Publish-Subscribe com RabbitMQ nos exchanges `sd.traffic`, `sd.control` e `sd.time`.
- Sensores publicando telemetria com relógio lógico de Lamport.
- Atuadores assinando eventos, reordenando por chave lógica `(lamport, sensor_id)` e registrando `PROCESSADO_ORDEM_LOGICA`.
- Eleição de líder estilo Bully: vence o maior `ACTUATOR_ID` vivo.
- Prevenção de split-brain: o líder só existe quando há quórum absoluto, isto é, maioria estrita.
- Heartbeats para detecção de falhas.
- Checkpoints locais dos atuadores em volumes Docker, recuperando estado após `docker kill`.
- Sincronização interna de relógio físico por variação do algoritmo de Cristian usando o próprio Pub-Sub.

## Comandos úteis para a apresentação

Ver logs principais:

```powershell
docker compose logs -f sensor-a sensor-b sensor-c actuator-1 actuator-2 actuator-3 actuator-4
```

Matar o líder atual:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\kill-leader-demo.ps1
```

Aplicar latência e perda de pacotes no broker:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\chaos-latency.ps1 -Delay 400ms -Jitter 120ms -Loss 5%
```

Remover caos:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\chaos-clear.ps1
```

Forçar cenário sem quórum:

```powershell
docker kill sd-actuator-3 sd-actuator-4
```

Com quatro atuadores, apenas dois vivos não formam maioria estrita. Os logs devem mostrar `SEM QUORUM` e modo de segurança.

Reiniciar tudo preservando checkpoints:

```powershell
docker compose up -d
```

Limpar volumes de checkpoint:

```powershell
docker compose down -v
```

## Mapeamento dos módulos

- Módulo 1: `docker-compose.yml`, `src/chaos_proxy.py` e `scripts/chaos-*.ps1`.
- Módulo 2: `src/sensor.py`, `src/messages.py`.
- Módulo 3: `src/actuator.py`.
- Módulo 4: `src/checkpoint.py`, heartbeats em `src/actuator.py` e sincronização em `src/time_coordinator.py`.
