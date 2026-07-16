# Roteiro de Apresentacao - SD-Trafego

Projeto: Sistema Distribuido de Telemetria e Controle de Trafego Urbano Critico

Integrantes: Aluno 1 e Aluno 2

Tempo sugerido: 10 minutos

## 1. Visao Geral do Trabalho

O projeto implementa um prototipo de sistema distribuido para monitoramento e controle de trafego urbano em tempo real. A ideia central e simular sensores espalhados pela cidade publicando dados de fluxo de veiculos, enquanto atuadores representam semaforos inteligentes que recebem esses dados e decidem como controlar o trafego.

A comunicacao entre os componentes usa o modelo Publish-Subscribe. Em vez de sensores enviarem mensagens diretamente para cada atuador, eles publicam eventos em um broker central, o RabbitMQ. Os atuadores assinam os topicos de interesse e recebem as mensagens de forma assincrona.

O sistema foi montado com Docker Compose e roda em multiplos conteineres:

- `rabbitmq`: broker Pub/Sub.
- `chaos-proxy`: proxy que injeta atraso e perda de pacotes.
- `sensor-a`, `sensor-b`, `sensor-c`: produtores de telemetria.
- `actuator-1`, `actuator-2`, `actuator-3`, `actuator-4`: consumidores e atuadores de semaforo.
- `time-coordinator`: coordenador de sincronizacao de relogio fisico.

O objetivo nao e apenas funcionar no cenario ideal. O projeto demonstra comportamento sob falhas: atraso de rede, perda de pacotes, morte do lider, reeleicao, quorum e recuperacao por checkpoint.

## 2. Tecnologias Usadas

- Python 3.12.
- Docker Compose.
- RabbitMQ como middleware Pub-Sub.
- Biblioteca `pika` para comunicacao AMQP.
- Scripts PowerShell para demonstracao de caos e falhas.
- Volumes Docker para persistencia dos checkpoints.

## 3. Arquitetura do Sistema

Fluxo principal:

1. Os sensores geram leituras de trafego.
2. Cada leitura recebe um relogio logico de Lamport.
3. A mensagem e publicada no RabbitMQ pelo `chaos-proxy`.
4. O `chaos-proxy` pode atrasar ou descartar pacotes para simular rede instavel.
5. Os atuadores recebem as mensagens.
6. Os atuadores trocam heartbeats.
7. Um lider e eleito pelo algoritmo Bully com quorum absoluto.
8. Somente o lider processa as mensagens de trafego.
9. O lider processa as mensagens por ordem logica, nao por ordem fisica de chegada.
10. O estado do atuador e salvo em checkpoint local.

Arquivos principais:

- `docker-compose.yml`: define toda a infraestrutura.
- `src/sensor.py`: sensores produtores.
- `src/messages.py`: envelope das mensagens e relogio de Lamport.
- `src/time_coordinator.py`: sincronizacao de tempo fisico.
- `src/chaos_proxy.py`: injecao de atraso e perda de pacotes.
- `src/actuator.py`: atuadores, eleicao, quorum, processamento e heartbeats.
- `src/checkpoint.py`: persistencia local.
- `scripts/chaos-latency.ps1`: ativa caos de rede.
- `scripts/chaos-clear.ps1`: remove caos de rede.
- `scripts/kill-leader-demo.ps1`: mata o lider atual.

## 4. Conceitos de Sistemas Distribuidos Demonstrados

### Processos

Cada conteiner representa um processo independente. Sensores, atuadores, broker, proxy e coordenador de tempo executam separadamente e se comunicam por rede.

### Comunicacao

A comunicacao e baseada em eventos com Publish-Subscribe. Os sensores nao conhecem diretamente os atuadores. Eles publicam eventos no RabbitMQ, e os atuadores recebem os eventos assinando os topicos.

### Assincronismo

O sistema nao assume que as mensagens chegam na ordem em que foram enviadas. O `chaos-proxy` pode atrasar e descartar pacotes, criando um ambiente de rede nao confiavel.

### Relogio Logico de Lamport

Cada sensor incrementa um contador logico antes de enviar uma mensagem. O atuador usa esse valor para ordenar eventos. Isso evita depender do horario fisico dos conteineres.

### Sincronizacao de Relogio Fisico

Mesmo usando Lamport para ordenacao, o projeto tambem simula drift no relogio fisico dos sensores. Para corrigir esse desvio, foi implementada uma variacao do algoritmo de Cristian usando o proprio middleware Pub-Sub.

### Eleicao de Lider

Os atuadores precisam de um coordenador unico. Foi usado um algoritmo inspirado no Bully: entre os atuadores vivos, o maior ID vence.

### Quorum e Split-Brain

Para evitar dois lideres simultaneos, o sistema exige quorum absoluto. Com quatro atuadores, sao necessarios pelo menos tres atuadores vivos para eleger lider. Se nao houver maioria, o sistema entra em modo de seguranca.

### Heartbeats

Os atuadores enviam mensagens periodicas de heartbeat. Se um atuador deixa de enviar heartbeat, os outros assumem que houve falha.

### Checkpoints

Cada atuador salva seu estado local em volume Docker. Se o conteiner cair e for reiniciado, ele recupera o numero de mensagens processadas, o ultimo Lamport e a fase do semaforo.

## 5. Comandos Para a Demonstracao

Subir o sistema:

```powershell
docker compose up --build -d
```

Ver status dos conteineres:

```powershell
docker compose ps
```

Ver logs gerais:

```powershell
docker compose logs -f sensor-a sensor-b sensor-c actuator-1 actuator-2 actuator-3 actuator-4 chaos-proxy time-coordinator
```

Ver logs dos sensores e sincronizacao:

```powershell
docker compose logs -f sensor-a sensor-b sensor-c time-coordinator
```

Ver logs dos atuadores:

```powershell
docker compose logs -f actuator-1 actuator-2 actuator-3 actuator-4
```

Aplicar atraso e perda de pacotes:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\chaos-latency.ps1 -Delay 400ms -Jitter 100ms -Loss 2%
```

Remover caos:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\chaos-clear.ps1
```

Matar o lider atual:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\kill-leader-demo.ps1
```

Forcar cenario sem quorum:

```powershell
docker kill sd-actuator-3 sd-actuator-4
```

Reiniciar um atuador:

```powershell
docker compose up -d actuator-4
```

Limpar tudo e reiniciar do zero:

```powershell
docker compose down -v
docker compose up --build -d
```

## 6. O Que Procurar Nos Logs

Sensores publicando:

```text
PUBLICADO seq=... lamport=... cruzamento=...
```

Sincronizacao de tempo:

```text
Cristian sync: rtt=... offset_aplicado=...
respondeu sincronizacao para sensor-a
```

Eleicao de lider:

```text
ELEICAO BULLY COM QUORUM: vivos=[1, 2, 3, 4] quorum=3 lider=actuator-4
```

Processamento em ordem logica:

```text
PROCESSADO_ORDEM_LOGICA #... lider=actuator-4 chave=(lamport,sensor)
```

Sem quorum:

```text
SEM QUORUM: vivos=[...] quorum=3 -> modo de seguranca, sem lider
```

Checkpoint:

```text
atuador iniciado: id=4 quorum=3 checkpoint_processados=122 fase=NORMAL_CYCLE
```

Chaos proxy:

```text
proxy descartou pacote direcao=... bytes=...
```

## 7. Roteiro Completo - Aluno 1

O Aluno 1 apresenta a primeira metade inteira: introducao, arquitetura, infraestrutura, sensores, relogios logicos, sincronizacao de tempo e caos de rede.

### Fala 1 - Abertura

"Boa noite, professor. Nosso projeto se chama SD-Trafego. Ele e um prototipo de sistema distribuido para telemetria e controle de trafego urbano. A ideia e simular sensores de rua enviando dados de fluxo de veiculos e semaforos inteligentes recebendo esses dados para tomar decisoes. O foco do trabalho nao e so enviar mensagens, mas mostrar como o sistema se comporta sob atraso, perda de pacotes, falha de no e recuperacao."

### Fala 2 - Visao Geral da Arquitetura

"A arquitetura usa Publish-Subscribe. Os sensores nao enviam diretamente para os atuadores. Eles publicam mensagens em um broker RabbitMQ, e os atuadores assinam os eventos de trafego. Isso desacopla produtores e consumidores, que e uma caracteristica importante em sistemas distribuidos."

"No Docker Compose temos varios conteineres. O `rabbitmq` e o broker. O `chaos-proxy` fica entre os clientes e o RabbitMQ para simular uma rede instavel. Temos tres sensores, quatro atuadores e um coordenador de tempo."

Mostrar:

```powershell
docker compose ps
```

Depois abrir `docker-compose.yml` e apontar rapidamente:

- `rabbitmq`
- `chaos-proxy`
- `sensor-a`, `sensor-b`, `sensor-c`
- `actuator-1` a `actuator-4`
- `time-coordinator`

### Fala 3 - Sensores Como Publishers

"Agora olhando o modulo dos sensores, cada sensor e um processo independente. Ele gera leituras com quantidade de veiculos, velocidade media e identificacao do cruzamento. Cada leitura vira uma mensagem publicada no exchange de trafego."

Abrir `src/sensor.py`.

Pontos para comentar:

- `Sensor.publish_telemetry()`
- `vehicle_count`
- `avg_speed_kmh`
- `intersection_id`
- `broker.publish(...)`

Fala:

"Aqui o sensor cria o payload da telemetria e publica no RabbitMQ. O importante e que cada mensagem carrega tambem um relogio logico."

### Fala 4 - Relogio de Lamport

Abrir `src/messages.py`.

Fala:

"Como a rede pode atrasar mensagens, a ordem fisica de chegada nao e confiavel. Por isso usamos relogio logico de Lamport. Cada sensor incrementa seu contador antes de enviar uma mensagem. No destino, o atuador consegue ordenar os eventos pela chave logica."

Mostrar:

```text
lamport=self.clock.tick()
```

Fala:

"Isso atende a restricao de inversao temporal: o sistema nao depende de qual mensagem chegou primeiro pela rede, mas sim da ordem logica carregada na propria mensagem."

### Fala 5 - Drift de Relogio Fisico e Cristian

Abrir `src/time_coordinator.py` e depois voltar para `src/sensor.py`.

Fala:

"O enunciado tambem pede deriva de relogio fisico. Cada sensor tem um drift artificial configurado no Compose, por exemplo um sensor acelerado e outro atrasado. Para corrigir isso, implementamos uma variacao do algoritmo de Cristian."

"O sensor envia uma requisicao de tempo pelo Pub-Sub. O coordenador responde com o horario dele. O sensor mede o tempo de ida e volta, estima o RTT e aplica um offset no seu relogio interno."

Mostrar logs:

```powershell
docker compose logs -f sensor-a sensor-b sensor-c time-coordinator
```

Apontar linhas:

```text
Cristian sync: rtt=... offset_aplicado=...
respondeu sincronizacao para sensor-a
```

### Fala 6 - Chaos Proxy

Abrir `src/chaos_proxy.py`.

Fala:

"Para simular rede nao confiavel, usamos um conteiner proxy entre os clientes e o RabbitMQ. Ele pode aplicar delay, jitter e perda de pacotes. Fizemos assim porque no Docker Desktop do Windows o `tc/netem` nao recebe permissao real de kernel, e o enunciado permite o uso de conteineres proxy."

Aplicar caos:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\chaos-latency.ps1 -Delay 400ms -Jitter 100ms -Loss 2%
```

Mostrar:

```powershell
docker compose logs -f chaos-proxy
```

Apontar:

```text
proxy descartou pacote
```

### Fala 7 - Transicao Para o Aluno 2

"Com isso, eu mostrei a parte de infraestrutura, publicacao dos sensores, relogio logico, sincronizacao de tempo e caos de rede. Agora o segundo modulo mostra o que os atuadores fazem com essas mensagens: eleicao de lider, quorum, processamento ordenado, tolerancia a falhas e recuperacao."

## 8. Roteiro Completo - Aluno 2

O Aluno 2 apresenta a segunda metade inteira: atuadores, subscribers, ordenacao causal, eleicao de lider, quorum, heartbeats, checkpoints e testes de falha.

### Fala 1 - Atuadores Como Subscribers

Abrir `src/actuator.py`.

Fala:

"Agora vou apresentar os atuadores, que representam semaforos inteligentes. Cada atuador assina os eventos de trafego publicados pelos sensores. Todos recebem as mensagens, mas somente o lider pode processar e tomar decisoes."

Pontos para mostrar:

- `on_traffic`
- `self.buffer`
- `process_ready_telemetry`

Fala:

"Quando uma mensagem chega, ela nao e processada imediatamente. Ela entra em um buffer ordenado por Lamport e sensor. Isso permite lidar com mensagens que chegaram atrasadas."

### Fala 2 - Prova de Ordenacao Logica

Mostrar logs:

```powershell
docker compose logs -f actuator-4
```

Fala:

"Aqui nos logs aparece `RECEBIDO`, que e a ordem fisica de chegada, e depois aparece `PROCESSADO_ORDEM_LOGICA`, que e a ordem usada pelo lider. A chave mostra o Lamport e o sensor. Mesmo com mensagens chegando fora de ordem, o processamento segue a ordem logica."

Apontar:

```text
PROCESSADO_ORDEM_LOGICA #... chave=(5,sensor-c)
PROCESSADO_ORDEM_LOGICA #... chave=(6,sensor-c)
PROCESSADO_ORDEM_LOGICA #... chave=(7,sensor-a)
```

Fala:

"Essa e a validacao da restricao A: o sistema nao processa simplesmente pela ordem de chegada da rede."

### Fala 3 - Heartbeats

Fala:

"Para detectar falhas, os atuadores enviam heartbeats periodicos. Cada atuador mantem uma tabela dos ultimos heartbeats recebidos. Se um atuador para de enviar heartbeat, os outros deixam de considera-lo vivo."

Mostrar em `src/actuator.py`:

- `publish_heartbeat_loop`
- `alive_ids`

### Fala 4 - Eleicao de Lider Estilo Bully

Fala:

"O controle dos semaforos exige um coordenador unico. Por isso implementamos uma eleicao baseada no Bully. Entre os atuadores vivos, o maior ID vence. Como temos quatro atuadores, o `actuator-4` normalmente vira lider quando todos estao ativos."

Mostrar:

```text
ELEICAO BULLY COM QUORUM: vivos=[1, 2, 3, 4] quorum=3 lider=actuator-4
```

Fala:

"Mas nao basta escolher o maior ID. Tambem exigimos quorum absoluto."

### Fala 5 - Quorum e Prevencao de Split-Brain

Fala:

"Com quatro atuadores, a maioria estrita e tres. Entao so existe lider se pelo menos tres atuadores estiverem vivos. Se houver apenas dois, o sistema nao elege lider e entra em modo de seguranca. Isso evita split-brain, que seria ter dois grupos separados com dois lideres diferentes."

Mostrar no codigo:

```text
self.quorum = (self.total_actuators // 2) + 1
```

Mostrar tambem:

```text
SEM QUORUM: vivos=[...] quorum=3 -> modo de seguranca, sem lider
```

Para demonstrar sem quorum, opcional:

```powershell
docker kill sd-actuator-3 sd-actuator-4
```

Observacao para a apresentacao: se o tempo estiver curto, nao fazer esse teste ao vivo. Basta explicar e mostrar no codigo.

### Fala 6 - Matar o Lider e Reeleger

Fala:

"Agora vamos demonstrar falha de lider. O script identifica o lider atual pelos logs e executa `docker kill` nele."

Executar:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\kill-leader-demo.ps1
```

Depois:

```powershell
docker compose logs -f actuator-1 actuator-2 actuator-3 actuator-4
```

Fala:

"Depois que o lider morre, os heartbeats dele param. Os outros atuadores detectam isso, recalculam os vivos e elegem um novo lider se ainda houver quorum."

Apontar:

```text
ELEICAO BULLY COM QUORUM: vivos=[1, 2, 3] quorum=3 lider=actuator-3
```

### Fala 7 - Checkpoints e Recuperacao

Abrir `src/checkpoint.py` e depois `src/actuator.py`.

Fala:

"Para tolerancia a falhas, cada atuador salva checkpoint local. O checkpoint guarda quantas mensagens ele ja processou, o ultimo Lamport e a fase atual do semaforo."

Mostrar:

```text
checkpoint_processados=...
```

Reiniciar atuador morto:

```powershell
docker compose up -d actuator-4
```

Ver logs:

```powershell
docker compose logs actuator-4 | Select-String "atuador iniciado"
```

Fala:

"Aqui vemos que ele voltou carregando o valor anterior de `checkpoint_processados`. Isso mostra que o estado nao foi perdido com a queda do conteiner."

### Fala 8 - Fechamento

"Concluindo, o projeto atende aos pontos principais do enunciado: comunicacao Pub-Sub, conteinerizacao, rede instavel, relogio logico, sincronizacao de tempo, eleicao de lider, quorum para evitar split-brain, heartbeats e checkpoints. A demonstracao mostra que o sistema continua funcionando mesmo quando a rede atrasa mensagens e quando o lider cai."

## 9. Ordem Recomendada da Apresentacao Ao Vivo

1. Aluno 1 sobe ou confirma o sistema:

```powershell
docker compose ps
```

2. Aluno 1 mostra arquitetura no `docker-compose.yml`.

3. Aluno 1 mostra sensores e Lamport.

4. Aluno 1 mostra Cristian sync nos logs.

5. Aluno 1 aplica caos de rede.

6. Aluno 2 mostra atuadores.

7. Aluno 2 mostra processamento em ordem logica.

8. Aluno 2 mata o lider.

9. Aluno 2 mostra reeleicao.

10. Aluno 2 reinicia atuador e mostra checkpoint.

## 10. Plano B Se Algo Der Errado Ao Vivo

Se os logs estiverem muito grandes:

```powershell
docker compose logs --tail 80 actuator-4
```

Se o lider nao aparecer rapido:

```powershell
docker compose logs --tail 120 actuator-1 actuator-2 actuator-3 actuator-4
```

Se o PowerShell bloquear script:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\kill-leader-demo.ps1
```

Se precisar reiniciar tudo:

```powershell
docker compose down -v
docker compose up --build -d
```

Se o tempo estiver acabando, priorizar mostrar:

1. `PUBLICADO seq=... lamport=...`
2. `Cristian sync`
3. `PROCESSADO_ORDEM_LOGICA`
4. `ELEICAO BULLY COM QUORUM`
5. `checkpoint_processados`

## 11. Resumo Para Decorar

Aluno 1:

"Eu explico como os eventos nascem e trafegam: Docker, RabbitMQ, sensores, Lamport, Cristian e chaos proxy."

Aluno 2:

"Eu explico como os eventos sao consumidos com seguranca: atuadores, ordenacao logica, Bully, quorum, heartbeats, falha do lider e checkpoints."

Mensagem final:

"O sistema distribuido foi projetado para ser demonstrado sob falha. A parte importante nao e apenas funcionar, mas continuar consistente quando mensagens atrasam, nos caem e relogios divergem."
