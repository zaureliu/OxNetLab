# OxNetLab

Painel local de **Network Operations / Observability** para monitoramento em tempo real do próprio computador e de destinos de rede explicitamente configurados pelo usuário.

> Projeto desenvolvido como benchmark de engenharia de software (OX ALPHA BENCHMARK #01).
> Toda telemetria exibida é **real**: coletada via psutil, ping.exe, resolução DNS do sistema e requisições HTTP httpx. Nenhum dado simulado.

---

## Objetivo

Funcionar como um pequeno laboratório de NOC local:

- coletar métricas reais do Windows (CPU, RAM, disco, rede, uptime);
- monitorar destinos ICMP configuráveis (padrão: localhost, gateway detectado, `1.1.1.1`, `8.8.8.8`);
- executar checks periódicos de DNS e HTTP;
- armazenar histórico em SQLite;
- detectar condições anormais através de uma engine de alertas com deduplicação e cooldown;
- apresentar tudo num dashboard moderno atualizado por WebSocket (sem F5).

## Arquitetura

```
┌─────────────────────────────┐         ┌──────────────────────────────┐
│  Frontend (React+TS+Vite)   │  REST   │  Backend (FastAPI/Uvicorn)   │
│  Dashboard/System/Network/  │ ──────▶ │  /api/* routers              │
│  Targets/DNS/HTTP/Alerts/   │ ◀────── │  MonitorService (loop async) │
│  History/Settings           │   WS    │    ├─ SystemCollector(psutil)│
└─────────────────────────────┘         │    ├─ ping.exe parser PT/EN  │
        ▲ proxy /api,/ws                │    ├─ DNS getaddrinfo        │
        │                               │    ├─ HTTP checks (httpx)    │
   vite dev server                      │    └─ AlertEngine            │
                                        │  SQLAlchemy → SQLite         │
                                        │  WS broadcast (/ws)          │
                                        └──────────────────────────────┘
```

- O **MonitorService** roda um loop asyncio no lifespan do FastAPI: a cada ciclo coleta métricas do sistema, dispara pings concorrentes aos alvos habilitados, executa checks de DNS/HTTP nos intervalos configurados, avalia alertas, aplica retenção e transmite tudo via WebSocket.
- As taxas de upload/download são calculadas pela diferença entre amostras consecutivas de `psutil.net_io_counters` dividida pelo tempo decorrido.
- Latência min/max/média, jitter (diferença absoluta média entre amostras consecutivas) e packet loss são calculados sobre uma janela das últimas 30 sondas por destino.
- Ping usa `ping.exe` (`-n 1 -w <timeout>`) com parser tolerante a saída em **inglês e português** (`time=`/`tempo=`, marcadores de timeout/unreachable dos dois idiomas).

## Pré-requisitos

- Windows 10/11
- Python 3.10+ no PATH
- Node.js LTS (18+) e npm no PATH

Não há dependência de cloud, API paga ou secrets externos.

## Instalação

```bat
setup_windows.bat
```

O script verifica Python e Node, cria `.venv`, instala dependências do backend e frontend, cria `backend\.env` a partir de `.env.example` e informa claramente qualquer falha.

## Execução

```bat
run_dev.bat          :: backend + frontend em janelas separadas
run_backend.bat      :: somente backend
run_frontend.bat     :: somente frontend
```

| Serviço  | URL padrão                    |
| -------- | ----------------------------- |
| Backend  | http://127.0.0.1:8000 (+ `/docs` Swagger) |
| Frontend | http://127.0.0.1:5173         |

O backend faz bind **apenas em 127.0.0.1**. Se a porta 8000 estiver ocupada por outro aplicativo, altere `OXNET_PORT` em `backend\.env` — o frontend lê a mesma variável para apontar o proxy automaticamente (o projeto nunca mata processos existentes).

## Testes

```bat
run_tests.bat                        :: pytest + vitest + build check
.venv\Scripts\python.exe -m pytest backend\tests -v    :: só backend
cd frontend && npm run test                            :: só frontend
.venv\Scripts\python.exe scripts\smoke_test.py         :: E2E sobe app real
```

Cobertura backend: health, database/schema/settings seed, system collector (valores reais), parser de ping PT-BR/EN-US, jitter/packet loss, CRUD de targets, settings API, export CSV/JSON, ciclo completo do monitor, retenção, WebSocket (pong + broadcast), alert engine (regras, dedup, cooldown, auto-resolução).

Cobertura frontend: formatters, API client (URLs, erros, validação), componentes críticos (LineChart, Gauge, StatusDot).

## Endpoints principais

```
GET  /api/health                     estado de app/banco/coletor
GET  /api/system/current             coleta on-demand
GET  /api/system/latest              última amostra persistida
GET  /api/network                    interfaces + taxas atuais
GET  /api/targets                    destinos + status agregado
POST /api/targets                    criar destino (validação anti-duplicidade)
PATCH/DELETE /api/targets/{id}       editar / remover
GET  /api/targets/{id}/history       latências históricas
GET  /api/metrics/history?minutes=&max_points=
GET  /api/alerts?status=&severity=&type=&minutes=
POST /api/alerts/{id}/ack            acknowledge
GET  /api/dns/results | POST /api/dns/check | GET/PUT /api/dns/domains
GET  /api/http-monitor/endpoints | POST/PATCH/DELETE .../endpoints[/{id}]
POST /api/http-monitor/endpoints/{id}/check
GET  /api/http-monitor/results
GET  /api/settings | PUT /api/settings
GET  /api/export/{dataset}?format=csv|json&minutes=&limit=
WS   /ws                             eventos: metrics, targets, dns, http, alerts
```

## Estrutura

```
OxNetLab/
├── backend/
│   ├── app/
│   │   ├── api/            routers REST + WebSocket
│   │   ├── collectors/     system_collector, ping_service, dns_service, http_check_service
│   │   ├── services/       monitor_service, alert_engine, settings_service,
│   │   │                   stats_service, target_status, export_service
│   │   ├── config.py       configuração via env (.env)
│   │   ├── database.py     engine SQLAlchemy + bootstrap SQLite
│   │   ├── models.py       modelos ORM
│   │   ├── schemas.py      schemas Pydantic v2
│   │   ├── ws_manager.py   fan-out WebSocket
│   │   ├── logging_config.py
│   │   └── main.py         factory da app + seeds
│   ├── data/               oxnetlab.db (gitignored)
│   └── tests/              suíte pytest
├── frontend/
│   └── src/
│       ├── api/client.ts   cliente REST tipado
│       ├── components/     LineChart SVG próprio, ui.tsx
│       ├── hooks/          useWebSocket (reconexão), usePolling
│       ├── lib/format.ts   transformações de dados
│       ├── pages/          Dashboard, System, Network, Targets, DNS,
│       │                   HttpMonitor, Alerts, History, Settings
│       └── types/api.ts    tipos espelhando schemas do backend
├── scripts/smoke_test.py   E2E automatizado
├── .vscode/tasks.json
├── setup_windows.bat · run_backend.bat · run_frontend.bat · run_dev.bat · run_tests.bat
└── README.md · CHANGELOG.md · PROJECT_STATUS.md · TEST_REPORT.md
```

## Troubleshooting

| Problema | Causa provável | Solução |
| --- | --- | --- |
| `Backend exited with an error ... port already in use` | porta 8000 usada por outro app | mude `OXNET_PORT` no `backend\.env` (ex.: 8010); rode `run_frontend.bat` para o proxy acompanhar |
| Health mostra `collector_running: false` | primeiro ciclo ainda não terminou | aguarde alguns segundos após subir |
| Todos os destinos offline exceto localhost | firewall bloqueando ICMP ou sem internet | verifique conectividade; os alvos públicos exigem internet |
| Gráficos vazios nos primeiros segundos | histórico ainda vazio | aguarde 2–3 ciclos de coleta |
| `npm run dev` não abre | node_modules ausente | rode `setup_windows.bat` novamente |

## Limitações conhecidas

- Respostas `time<1ms` do ping são registradas como **0,5 ms** (convenção de ponto médio documentada).
- DNS usa exclusivamente o resolver do sistema (`getaddrinfo`), registrado como `system-resolver`; não há consulta direta a servidores específicos.
- Checks HTTP fazem GET; SSL é sempre verificado (erros de certificado contam como falha, nunca silenciados).
- Sem autenticação: a aplicação é para uso **local** em 127.0.0.1 apenas.
- Jitter segue a aproximação RFC 3550 simplificada (diferença absoluta média), adequada para observabilidade local.
