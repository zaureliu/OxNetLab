# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [Unreleased]

## [1.2.2] - 2026-09-03

### Corrigido
- Events / Alerts compacto: empilhado com Qualidade; altura pelo conteúdo, scroll interno se crescer.
- Health de volumes: limiar absoluto de GB só em discos ≥ 8 GB; volumes pequenos quase vazios não viram CRITICAL.
- Drops/errors: total acumulado + delta recente (nunca negativo; reset/troca de iface → 0 recente).
- CPU do processo: rótulo Process CPU (100% = 1 logical CPU no psutil) e host share quando há vários núcleos.
- Destinos: coluna Avail a partir das amostras existentes.
- Startup: overall INITIALIZING até a primeira amostra; sem CRITICAL falso de collector parado.

### Adicionado (NOC dashboard 1.2.1)
- Monitor Mode: volumes por disco, qualidade (min/avg/max/p95/disponibilidade), interface ativa
  (link, util, pkts, erros, drops, TCP), top 5 processos, autodiagnóstico OxNetLab, event feed.
- Gráficos compactos CPU+RAM, RX+TX, latência+jitter; layout preenche a área inferior em 1920×1080.
- Collector: swap, disk IO, thread count, self CPU/RAM; temperatura só se o SO a expor.

### Adicionado (aplicação portátil e Monitor Mode 1.2.0)
- Modo operacional **Monitor Mode** (somente leitura): backend rejeita mutações com HTTP 403;
  a UI oculta controles de alteração. A distribuição portátil inicia nesse modo.
- Empacotamento Windows portátil (PyInstaller onedir + WebView2): `package_windows.bat`
  gera `release/OxNetLab-Portable/OxNetLab.exe` sem instalador, Python ou Node no destino.
- Lifecycle da janela: instância única, bind loopback, espera de health, encerramento
  limpo do backend filho, logs rotativos e SQLite em `%LOCALAPPDATA%\OxNetLab\`.
- Fullscreen (F11 / botão) e dashboard responsivo (grid, clamp, container queries)
  para 1366×768 até 3840×2160.
- Disponibilidade por métrica `AVAILABLE` / `DEGRADED` / `UNAVAILABLE` / `REQUIRES_ELEVATION`.
- `GET /api/runtime` (modo, versão, bind).

### Corrigido
- Bootstrap do frontend falhava por completo se um único GET falhasse (`Promise.all`);
  agora cada métrica degrada isoladamente (`Promise.allSettled`).
- Evento WebSocket `health` sobrescrevia `status`/`database_ok`/`version`.
- `ping.exe` podia ficar órfão se o ciclo fosse cancelado no shutdown.
- Tráfego de loopback podia entrar no agregado de throughput (detecção inconsistente).
- Gráficos com largura fixa: ResizeObserver no container.

### Adicionado (dashboard de monitoramento contínuo)
- Health operacional determinístico `HEALTHY` / `WARNING` / `CRITICAL` em `GET /api/health`
  (`overall`, `checks`, `reasons`, `active_alert_count`) e evento WebSocket `health`.
  Checks: aplicação, interface local, gateway, Internet, DNS — sem sondas extras.
- Snapshot de sistema com hostname, SO, interface ativa, IPv4 e bytes TX/RX (campos live,
  não persistidos). `GET /api/network` inclui `active_interface`.
- Persistência de alertas CPU/RAM: setting `alert_persistence_samples` (default 3) para
  ignorar spikes isolados.
- Monitor Mode em `/monitor`: layout full-viewport para tela dedicada 16:9 (relógio,
  uptime, health, métricas, conectividade, destinos, alertas recentes).
- Sparklines SVG (CPU, RAM, RX/TX, latência, jitter, packet loss) e histórico limitado
  no frontend (90 pontos de métricas, 60 de ping).
- Contexto único de telemetria e um único WebSocket compartilhado.

### Alterado
- UI redesenhada como dashboard de observabilidade (tema escuro denso, hierarquia
  visual, cards compactos, sem neon/glassmorphism).
- Polling: fallback só com WS offline; refresh leve de network/health a 20 s com WS
  online; guards in-flight nas páginas History/Alerts/DNS/HTTP.
- Versão do produto: 1.1.0.

### Corrigido (auditoria técnica completa)
- Endereços de destino iniciando com `-` ou `/` eram aceitos e poderiam ser
  interpretados como flags do `ping.exe` (injeção de argumentos); agora são
  rejeitados no collector e na API de targets, com testes de regressão.
- `GET /api/system/latest` retornava `process_count` fixo em 0; agora reporta a
  contagem real de processos (campo não persistido por amostra), com teste.
- Export CSV permitia formula injection: células iniciadas por `=`, `+`, `-`,
  `@` ou tab recebem prefixo de neutralização, com teste.
- Frontend: polling (`usePolling` e Dashboard) podia sobrepor requisições quando
  uma resposta demorava mais que o intervalo; guard in-flight adicionado.

### Alterado
- Porta padrão dos arquivos versionados mantida em **8000** (consistente com
  `config.py`, `vite.config.ts`, `run_backend.bat` e README); overrides locais
  continuam no `backend\.env` (gitignored).

### Adicionado (preparação para GitHub)
- `docs/ARCHITECTURE.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`.
- `.github/`: workflow de CI (backend Windows + frontend Linux), dependabot,
  templates de issue e de pull request.
- `.gitignore` ampliado (`.env.*`, `logs/`, caches Ruff/Vite, SQLite variants).
- Documentação de auditoria: `AUDIT_BASELINE.md`, `STRUCTURE_AUDIT.md`,
  `FULL_AUDIT_REPORT.md`, `GITHUB_RELEASE_PLAN.md`.

## [1.0.0] — 2026-08-22

### Adicionado (backend)
- FastAPI + Uvicorn com bind restrito a 127.0.0.1 e CORS para o frontend dev.
- MonitorService: loop asyncio no lifespan coletando métricas, pingando destinos,
  executando checks de DNS/HTTP, avaliando alertas, aplicando retenção e
  transmitindo eventos via WebSocket.
- SystemCollector (psutil): CPU total e por núcleo, frequência, RAM usada/disponível/%,
  discos com espaço livre, uptime, contagem de processos, interfaces (IPv4/IPv6/MAC,
  up/down, velocidade) e taxas de upload/download por diferença entre amostras.
- Ping via `ping.exe` com parser compatível com saída em inglês e português;
  latência atual/min/média/máx, jitter (RFC 3550 simplificado) e packet loss em janela de 30 sondas.
- Checks DNS reais via resolver do sistema (`getaddrinfo`) com domínios configuráveis.
- Checks HTTP via httpx com SSL sempre verificado; classificação online = 2xx/3xx.
- Engine de alertas: CPU/RAM/disco/destino offline/latência/packet loss/HTTP offline,
  severidades INFO→CRITICAL, deduplicação por (tipo, origem), cooldown configurável e
  auto-resolução quando a condição cessa.
- Persistência SQLite (SQLAlchemy 2.0): settings, amostras de métricas, resultados de
  ping/DNS/HTTP, endpoints HTTP e alertas; schema criado automaticamente no primeiro start.
- Retenção configurável com limpeza periódica das tabelas históricas.
- API REST completa (health, system, network, targets, metrics, alerts, dns,
  http-monitor, settings, export CSV/JSON) + `/ws` com broadcast tolerante a falhas.
- Seeds idempotentes: alvos padrão (localhost, gateway detectado via route print,
  1.1.1.1, 8.8.8.8), endpoint HTTP de demonstração e 12 configurações default.
- Logging estruturado em console com níveis ajustáveis e supressão de ruído de terceiros.

### Adicionado (frontend)
- React 18 + TypeScript estrito + Vite; roteamento com react-router-dom.
- 9 páginas: Dashboard, System, Network, Targets (CRUD completo), DNS (check on-demand +
  configuração de domínios + histórico), HTTP Monitor (CRUD + check + histórico),
  Alerts (filtros status/severidade/tipo + acknowledge), History (janelas 15m–24h),
  Settings (edição validada + downloads de export).
- Gráficos SVG próprios (LineChart) alimentados exclusivamente por dados reais da API/WS.
- Hook useWebSocket com reconexão exponencial e indicador de status na sidebar.
- Tema escuro moderno responsivo (1920×1080 até telas menores).

### Adicionado (qualidade)
- 61 testes pytest (health, database, collector real, parser PT/EN, estatísticas,
  CRUD, settings, export, ciclo do monitor, retenção, WS, alert engine).
- 17 testes vitest (formatters, API client, componentes críticos).
- Smoke test E2E automatizado (`scripts/smoke_test.py`) que sobe backend+frontend reais
  e valida 15 pontos, incluindo disparo real de alerta e WebSocket ao vivo.
- ESLint (frontend) limpo; build de produção passando com TypeScript estrito.
- Scripts Windows: setup_windows.bat, run_backend.bat, run_frontend.bat, run_dev.bat, run_tests.bat.
- Tasks do VS Code para backend, frontend, testes, build e smoke test.
