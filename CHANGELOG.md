# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [Unreleased]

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
