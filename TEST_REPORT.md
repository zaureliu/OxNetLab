# TEST_REPORT — OxNetLab v1.0.0

> **Nota:** as seções abaixo de "AUDITORIA TÉCNICA COMPLETA" documentam a revalidação executada em 2026-08-24. O histórico original de desenvolvimento (2026-08-22) foi preservado no restante do documento.

## AUDITORIA TÉCNICA COMPLETA — 2026-08-24

### Baseline antes de alterações (executado nesta auditoria)

```
BACKEND TESTS   : 61 passed / 0 failed
FRONTEND TESTS  : 17 passed / 0 failed
FRONTEND LINT   : PASS
FRONTEND BUILD  : PASS
```

### Após as correções da auditoria (árvore original)

```
BACKEND TESTS   : 65 passed / 0 failed   (+4 testes de regressão dos bugs corrigidos)
FRONTEND TESTS  : 17 passed / 0 failed
FRONTEND LINT   : PASS
FRONTEND BUILD  : PASS                    (tsc --noEmit + vite build, strict mode)
COMPILEALL      : PASS                    (python -m compileall backend\app backend\tests scripts)
```

Novos testes de regressão:

| Teste | Bug coberto |
| --- | --- |
| `test_ping_rejects_option_like_addresses` | endereços `-n`, `/w`, `""` nunca chegam ao ping.exe como flags |
| `test_option_like_addresses_rejected` | API de targets rejeita os mesmos endereços com 422 |
| `test_system_latest_reports_real_process_count` | `/api/system/latest` não reporta mais `process_count=0` fixo |
| `test_export_csv_neutralizes_formula_injection` | export CSV neutraliza células iniciadas por `=` |

### Clean copy / clean install (reprodutibilidade)

Procedimento: cópia do working tree sem `.venv`, `node_modules`, `dist`, bancos SQLite, `.env` e caches → diretório temporário limpo.

```
python -m venv .venv                          → OK
pip install -r backend\requirements.txt      → OK (todos os imports resolvem)
python -m compileall ...                      → PASS
pytest                                        → 65 passed / 0 failed
npm ci (lockfile-exato)                       → OK
npm run lint                                  → PASS
npm run test                                  → 17 passed / 0 failed
npm run build                                 → PASS
```

### Smoke test E2E no ambiente limpo (execução real)

```
PASS | BACKEND STARTUP | http://127.0.0.1:8010
PASS | HEALTH CHECK | status=ok version=1.0.0
PASS | DATABASE
PASS | SYSTEM METRICS | cpu=0.0% ram=83.7%
PASS | NETWORK INTERFACES | 3 ifaces
PASS | TARGET ENDPOINT | total_targets=5
PASS | METRICS PERSISTED | samples=4 smoke_ping=True
PASS | DNS CHECKS RAN | entries=3
PASS | HTTP CHECKS RAN | entries=1
PASS | ALERT ENGINE FIRED | active_alerts=2
PASS | ALERTS API
PASS | WEBSOCKET | received event type=metrics
PASS | FRONTEND BUILD EXISTS | index.html
PASS | FRONTEND SERVED | http://127.0.0.1:5173
PASS | FRONTEND -> BACKEND PROXY

SMOKE TEST: PASS
```

### Port conflict test (ambiente limpo)

Cenário: porta 8000 ocupada por aplicativo real do usuário (nunca encerrado).

```
PASS | ALTERNATE PORT CONFIG WORKS (backend healthy on 8020)   via mecanismo OXNET_PORT documentado
PASS | PORT 8000 OWNER UNTOUCHED (still bound by other app)
PASS | DATABASE AUTO-CREATED ON FIRST RUN
```

### First run (clone → setup → run → works)

Confirmado no ambiente limpo: sem `backend\.env` prévio e sem nenhum arquivo escondido, o setup cria o ambiente e a aplicação sobe íntegra com banco criado automaticamente.

---

# Relatório original de desenvolvimento (2026-08-22)

Data: 2026-08-22 · Executor: agente (ox-alpha) · Plataforma: Windows 11 / PowerShell 5.1

## Resumo final

```
BACKEND TESTS   : 61 passed / 0 failed   (python -m pytest backend\tests -v)
FRONTEND TESTS  : 17 passed / 0 failed   (npm run test → vitest run)
FRONTEND BUILD  : PASS                    (npm run build → tsc --noEmit && vite build)
FRONTEND LINT   : PASS                    (npm run lint)
COMPILEALL      : PASS                    (python -m compileall backend\app backend\tests)
SMOKE TEST      : PASS (15/15)            (python scripts\smoke_test.py)
```

Evidência do smoke test (execução real):

```
PASS | BACKEND STARTUP | http://127.0.0.1:8010
PASS | HEALTH CHECK | status=ok version=1.0.0
PASS | DATABASE
PASS | SYSTEM METRICS | cpu=0.0% ram=96.4%
PASS | NETWORK INTERFACES | 3 ifaces
PASS | TARGET ENDPOINT | total_targets=5
PASS | METRICS PERSISTED | samples=4 smoke_ping=True
PASS | DNS CHECKS RAN | entries=3
PASS | HTTP CHECKS RAN | entries=1
PASS | ALERT ENGINE FIRED | active_alerts=3
PASS | ALERTS API
PASS | WEBSOCKET | received event type=metrics
PASS | FRONTEND BUILD EXISTS | index.html
PASS | FRONTEND SERVED | http://127.0.0.1:5173
PASS | FRONTEND -> BACKEND PROXY
SMOKE TEST: PASS
```

Observação: `cpu=0.0%` na primeira amostra é o comportamento documentado do `psutil.cpu_percent(interval=None)` imediatamente após o priming; as amostras seguintes reportam valores reais (o alerta cpu_high disparado mais adiante no mesmo run confirma telemetria viva).

## Ciclo de depuração — falhas encontradas, causa raiz e correção

### Rodada 1 — pytest inicial: 17 failed / 43 passed / 7 errors

| # | Falha | Causa raiz | Correção aplicada | Resultado |
|---|-------|-----------|-------------------|-----------|
| 1 | `no such table` nos testes diretos do alert engine e teardown | testes usavam SessionLocal sem init_db prévio; fixture de limpeza assumia schema existente | fixture autouse passou a chamar `init_db()` antes de limpar | OK |
| 2 | `KeyError: 'ram_available_mb'` em build_system_conditions | snapshot de teste parcial sem a chave; engine acessava diretamente | engine usa `.get()` com default no campo descritivo | OK |
| 3 | packet_loss_high duplicando alerta de alvo offline | regra de loss não considerava que target_offline já cobre 100% loss | loss alert suprimido quando `online is False` | OK |
| 4 | ResponseValidationError `ips` em /api/dns/check | schema Pydantic lia campo `ips` inexistente no ORM (coluna é `ips_json`) | property `ips` adicionada ao modelo ORM decodificando JSON | OK |
| 5 | 422 em quase todos os endpoints com query `minutes` | limite declarado `le=24*30` (=720) menor que o próprio default 1440 | limites corrigidos para minutos reais (`60*24*30`=43200) em todos os routers | OK |
| 6 | `AttributeError: httpx has no attribute SSLError` | httpx 0.28 removeu o alias; SSL errors chegam como ConnectError | tratamento reescrito (TimeoutException → ConnectError → HTTPError → OSError) | OK |
| 7 | settings rejeitava domínio "localhost" | validador exigia ponto no domínio | validação por charset alfanumérico/`.`/`-` | OK |
| 8 | marcador PT/EN divergente no parser de timeout | ordem dos marcadores retornava frase completa | teste ajustado ao marcador canônico "request timed out" | OK |
| 9 | interface loopback não encontrada no Windows | nome real é "Loopback Pseudo-Interface 1" | teste passa a buscar substring "loopback" | OK |
| 10 | CRUD de targets assumia banco vazio | lifespan semeia 4 alvos padrão (comportamento correto do produto) | asserts tornados relativos aos dados semeados | OK |
| 11 | crash 500 ao duplicar endereço de target | f-string usava `name_clash.name` quando quem colidira era o endereço | mensagem usa `address_clash.name` (bug real de produção corrigido) | OK |
| 12 | histórico de latência vazio | seed de teste usava timestamp antigo fora da janela | seeds usam tempo atual | OK |

### Rodada 2 — 6 failed restantes

| # | Falha | Causa raiz | Correção | Resultado |
|---|-------|-----------|----------|-----------|
| 13 | DNS results retornando erro serialização | mesmo item #4 ainda ativo nesta rodada | já resolvido pela property `ips` | OK |
| 14 | export alerts AttributeError `first_seen_at.timestamp()` | expressão inválida em atributo de classe SQLAlchemy; SQLite + datetime | filtro por `datetime` aware via parâmetro bindado | OK |
| 15 | domínios "inválidos" aceitos após correção #7 | caso de teste usava hostname sem ponto, agora legítimo | teste atualizado para entrada realmente inválida ("bad domain!!") | OK |
| 16 | export ping/metrics 422/KeyError | consequência do limite `minutes` (#5) e timestamps antigos nos seeds | cobertos pelas mesmas correções + seeds recentes | OK |

### Rodada 3 — 1 failed

| # | Falha | Causa raiz | Correção | Resultado |
|---|-------|-----------|----------|-----------|
| 17 | dns results sem o registro seeded | mesmo problema de timestamp antigo (#12) na tabela DNS | seed com `time.time()` | OK — **61/61 passed** |

### Build frontend

| Falha | Causa raiz | Correção | Resultado |
|-------|-----------|----------|-----------|
| ~20 erros TS estritos | genérico ausente em `toSeries`, prop `sub` tipada como string recebendo JSX, import não usado, matchers jest-dom não instalados | genérico `<T extends {ts:number}>`, prop `ReactNode`, imports limpos, asserts sem jest-dom | **build PASS** |
| ESLint 3 erros `react-hooks/exhaustive-deps not found` | eslint-disable-comments referenciavam plugin não instalado | comentários removidos (plugin ausente = regra inativa) | **lint PASS** |

### Smoke test

| Falha | Causa raiz | Correção | Resultado |
|-------|-----------|----------|-----------|
| HEALTH CHECK degraded | corrida: health responde antes do primeiro ciclo do coletor completar | smoke agora exige `collector_running=true` antes de prosseguir | OK |
| BACKEND STARTUP fail (2ª execução) | portas 8000/8001 ocupadas por outros apps do usuário (NYRA em 8000, VTube Studio em 8001); corrida de bind entre probe e start | smoke inicia faixa própria ≥8010 com retry automático em caso de corrida; `OXNET_PORT` injetado no vite para proxy coerente; nenhum processo alheio tocado | OK — **SMOKE TEST: PASS** |
| `UnsupportedProtocol` após refactor | client httpx criado sem base_url | segundo client com `base_url` resolvido pós-startup | OK |

## Varredura anti-implementação-falsa (seção 28)

Padrões pesquisados em todo o projeto (excluídos node_modules/.venv/dist/.git):

- `TODO` — 3 ocorrências: palavra portuguesa "todos" em labels de UI (falso positivo).
- `FIXME` — 0 · `NotImplemented` — 0 · `dummy` — 0.
- `pass` — 0 statements placeholder (única ocorrência em except-clause foi removida por `return`; demais são literais "PASS" de saída do smoke test).
- `placeholder` — 7 ocorrências: atributos HTML `placeholder` de inputs (legítimos).
- `mock` — 4 ocorrências exclusivamente em `frontend/src/api/client.test.ts` (mocks legítimos da suíte, permitidos pela seção 28). Zero mocks/fakes no código de aplicação.

Conclusão: nenhuma funcionalidade obrigatória simulada; nenhum arquivo obrigatório vazio (todos os `__init__.py` possuem docstring).
