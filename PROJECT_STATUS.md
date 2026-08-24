# PROJECT_STATUS — OxNetLab v1.0.0

Atualizado em: 2026-08-24 (após auditoria técnica completa) · Ambiente: Windows, Python 3.11.9, Node v24.19.0, npm 11.17.0

## Estado atual

O projeto está **pronto para publicação no GitHub** (READY FOR GITHUB), pendendo apenas decisões do proprietário: licença e visibilidade do repositório. Nenhum push/remote/tag foi criado.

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
| Exportação CSV/JSON | ✅ completo | 5 datasets reais + mitigação de formula injection |
| Testes backend | ✅ 65 passed / 0 failed | inclui 4 regressões da auditoria |
| Testes frontend | ✅ 17 passed / 0 failed | vitest + testing-library |
| Build frontend | ✅ passou | `tsc --noEmit && vite build` com strict mode |
| Smoke test E2E (ambiente limpo) | ✅ 15/15 PASS | backend real + WS real + proxy real |
| Port conflict handling | ✅ validado | porta ocupada respeitada; configuração alternativa funcional; banco criado no primeiro run |
| Scripts Windows | ✅ completos | setup/run_backend/run_frontend/run_dev/run_tests com pausa em erro |
| Documentação | ✅ GitHub-ready | README novo, ARCHITECTURE, CONTRIBUTING, SECURITY, CODE_OF_CONDUCT, CHANGELOG, relatórios |
| CI / templates GitHub | ✅ preparados | `.github/workflows/ci.yml` (backend Windows + frontend Linux), dependabot, issue/PR templates |

## Auditoria 2026-08-24 — correções aplicadas

Detalhes completos em [FULL_AUDIT_REPORT.md](FULL_AUDIT_REPORT.md):

1. **Consistência de porta padrão** — arquivos versionados normalizados em 8000; overrides locais permanecem no `backend\.env` (gitignored).
2. **Argument injection no ping** — endereços iniciando com `-`/`/` são rejeitados (collector + API) com testes.
3. **`process_count=0` fixo em `/api/system/latest`** — agora reporta contagem real, com teste.
4. **CSV formula injection no export** — células iniciadas por `=`,`+`,`-`,`@`,tab neutralizadas, com teste.
5. **Race conditions de polling no frontend** — guard in-flight em `usePolling` e Dashboard.
6. **`.gitignore` ampliado** — `.env.*`, `logs/`, caches Ruff/Vite, variantes SQLite.

## Resultado final dos testes (pós-auditoria)

```
BACKEND TESTS   : 65 passed / 0 failed
FRONTEND TESTS  : 17 passed / 0 failed
FRONTEND BUILD  : PASS
FRONTEND LINT   : PASS
COMPILEALL      : PASS
SMOKE TEST      : PASS (15/15, ambiente limpo)
CLEAN INSTALL   : PASS
PORT CONFLICT   : PASS (3/3)
SECRET SCAN     : PASS · PERSONAL PATH SCAN: PASS · HISTORY SCAN: PASS
```

## Limitações restantes (honestas)

- Resposta `time<1ms` registrada como 0,5 ms (convenção documentada).
- DNS não consulta servidor específico — usa sempre o resolver do sistema.
- Sem autenticação/TLS: escopo deliberadamente local (127.0.0.1).
- Jitter é aproximação simplificada da RFC 3550.
- O frontend em produção espera proxy `/api`+`/ws` compatível (vite preview já configura); não há modo file://.
- Detecção do gateway via parsing numérico de `route print`; falha degrada com segurança (sem seed do gateway).
- Screenshots do README ainda não capturados (`docs/screenshots/` aguarda captura manual).

## Estado do Git

Repositório local com commit único de implementação + commit da auditoria. Nenhum push externo realizado. Licença e visibilidade: OWNER DECISION REQUIRED (ver [GITHUB_RELEASE_PLAN.md](GITHUB_RELEASE_PLAN.md)).
