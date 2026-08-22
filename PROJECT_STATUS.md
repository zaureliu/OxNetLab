# PROJECT_STATUS — OxNetLab v1.0.0

Atualizado em: 2026-08-22 · Ambiente: Windows 11, Python 3.11.9, Node v24.19.0, npm 11.17.0

## O que foi implementado

| Área | Status | Detalhes |
| --- | --- | --- |
| Backend FastAPI + Uvicorn (127.0.0.1) | ✅ completo | routers REST + `/ws`, lifespan com seeds e monitor loop |
| SystemCollector psutil | ✅ completo | CPU total/núcleos, RAM, discos, uptime, processos, interfaces IPv4/IPv6/MAC/up, taxas por delta de amostras |
| Ping monitor | ✅ completo | `ping.exe` assíncrono, parser PT-BR/EN-US, min/max/avg/jitter/loss em janela de 30 sondas |
| DNS checks | ✅ completo | getaddrinfo real, resolver registrado como `system-resolver`, domínios configuráveis via API |
| HTTP checks | ✅ completo | httpx, SSL verificado, classificação online = 2xx/3xx, CRUD de endpoints |
| Alert engine | ✅ completo | 7 regras, severidades INFO→CRITICAL, dedup por (tipo,origem), cooldown, auto-resolução, acknowledge |
| SQLite/SQLAlchemy | ✅ completo | 8 tabelas criadas automaticamente, retenção configurável com sweep periódico |
| WebSocket | ✅ completo | broadcast de metrics/targets/dns/http/alerts; reconexão exponencial no frontend |
| Frontend React+TS+Vite | ✅ completo | 9 páginas funcionais, gráficos SVG próprios, tema escuro responsivo |
| Exportação CSV/JSON | ✅ completo | 5 datasets a partir dos dados reais do banco |
| Testes backend | ✅ 61 passed / 0 failed | pytest, incluindo ciclo real do monitor e alert engine |
| Testes frontend | ✅ 17 passed / 0 failed | vitest + testing-library |
| Build frontend | ✅ passou | `tsc --noEmit && vite build` com strict mode |
| Smoke test E2E | ✅ 15/15 PASS | sobe app real, dispara alerta real, valida WS e proxy |
| Scripts Windows | ✅ completos | setup/run_backend/run_frontend/run_dev/run_tests com pausa em erro |
| Documentação | ✅ completa | README, CHANGELOG, PROJECT_STATUS, TEST_REPORT |

## O que foi executado de fato (evidências)

Comandos executados no ambiente durante o desenvolvimento:

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
python -m compileall backend\app backend\tests        → OK
python -m pytest backend\tests -v                      → 61 passed
cd frontend && npm install                             → 347 packages
cd frontend && npm run build                           → ✓ built in ~0.9s
cd frontend && npm run test                            → 17 passed
cd frontend && npm run lint                            → 0 erros
python scripts\smoke_test.py                           → SMOKE TEST: PASS (15 checks)
```

## Problemas encontrados → causa raiz → correção

Durante o desenvolvimento os primeiros runs de teste falharam; todas as falhas foram diagnosticadas e corrigidas (detalhes completos em TEST_REPORT.md):

1. **17 falhas iniciais no pytest** — causas múltiplas (schema ausente nos testes diretos de engine, campo faltante em snapshot parcial, limites errados em Query `minutes` (`le=24*30`=720 < default 1440), httpx 0.28 sem `SSLError`, serialização `ips` do ORM, timestamps antigos em seeds de teste). Todas corrigidas; suíte ficou verde.
2. **Health "degraded" no primeiro smoke** — corrida entre resposta HTTP e conclusão do primeiro ciclo do coletor. Correção: smoke aguarda `collector_running=true`.
3. **Proxy frontend→backend quebrado na máquina alvo** — portas 8000 e 8001 ocupadas por outros aplicativos do usuário (NYRA/VTube Studio). Correção: smoke move-se para porta livre ≥8010 e injeta `OXNET_PORT` no vite para o proxy acompanhar; nenhum processo alheio foi morto.
4. **ESLint: regra inexistente** referenciada em eslint-disable-comments. Correção: comentários removidos.
5. **Erros de TypeScript estrito** (tipagem genérica de `toSeries`, prop `sub` do Card, import não usado). Corrigidos.

## Resultado final dos testes

```
BACKEND TESTS   : 61 passed / 0 failed
FRONTEND TESTS  : 17 passed / 0 failed
FRONTEND BUILD  : PASS
FRONTEND LINT   : PASS (0 errors)
SMOKE TEST      : PASS (15/15 checks, incluindo ALERT ENGINE FIRED e WEBSOCKET)
```

## Limitações restantes (honestas)

- Resposta `time<1ms` registrada como 0,5 ms (convenção documentada).
- DNS não consulta servidor específico — usa sempre o resolver do sistema.
- Sem autenticação/TLS: escopo deliberadamente local (127.0.0.1).
- Jitter é aproximação simplificada da RFC 3550.
- O frontend em produção (build) espera ser servido com proxy `/api` compatível (vite preview já configura); não há modo file://.
- A detecção do gateway usa parsing de campos numéricos do `route print`; se falhar, apenas os alvos não-gateway são semeados (comportamento degradado seguro).

## Estado do Git

Repositório inicializado localmente dentro de OxNetLab/, commit único com a implementação validada. Nenhum push externo realizado.
