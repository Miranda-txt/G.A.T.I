# GATI — Registro incremental de implementação de Termos e Empréstimos V2

**Estado:** checkpoint parcial para publicação na branch de desenvolvimento; T01 aberta; T02 em implementação isolada; nenhuma liberação operacional.

**Base:** `Miranda-txt/G.A.T.I`, `feature/termos-emprestimos-v2`, `604c3e019db2e2f4ea834f41f88bde30dfe3c6ca`.

**Autoridade:** GATI-SPEC-TERM-002 v0.1.0 e plano de 25/11/2026 (T01–T14). O plano e a SPEC originais foram recuperados do ZIP aprovado. Este registro complementa o parecer `docs/adr/term-v2-t01-gate-review.md`, não o substitui.

## Evidências oficiais T01

- [Núcleo patrimonial #46052005006](https://github.com/Miranda-txt/G.A.T.I/actions/runs/46052005006): GREEN; 385 testes aprovados, 2 ignorados, 1 aviso; 201 arquivos já formatados. Steps de capacidade concorrente e corpus adversarial GREEN.
- [Segurança #46052005013](https://github.com/Miranda-txt/G.A.T.I/actions/runs/46052005013): GREEN.
- Corpus adversarial oficial: 64 jobs, 28 aceitos, 36 rejeitados; contagem extraída da saída JSON do workflow. Isso não comprova homologação visual, sandbox integral, R2 real ou execução contínua.

## Implementação T02 em área isolada

| Componente | Estado |
|---|---|
| `OutboxTask` e migration `0005_outbox_task.py` | Código escrito, sintaxe validada, validação Django/PostgreSQL pendente |
| `services/outbox_policy.py` | RED 27 falhas pela ausência da implementação; GREEN 27/27 em Python 3.13.5 |
| `services/outbox.py` | Código candidato com deduplicação, claims `SKIP LOCKED`, leases, fencing, backoff e tratamento sanitizado; integração pendente |
| `management/commands/processar_tarefas_termos.py` | Comando candidato com desligamento gracioso; sem handlers registrados; execução desabilitada |
| `test_term_v2_outbox.py` | Nove testes de integração escritos; coleta bloqueada por ausência do Django local |
| `settings/base.py` | Feature flag default off e parâmetros de worker |

### Rulings (provisórios até revisão integrada)

- O responsável autorizou a publicação do checkpoint parcial em um commit, alterando a estratégia anterior de esperar T01–T14. Nenhum merge ou deploy autorizado.
- Preparar T02 sem aprovação operacional da T01: nenhuma rota ou handler habilitado, nenhuma nova dependência. Não equivale ao encerramento de gate.
- IDs de recursos canônicos (PK positivo ou UUID), chave `tipo:recurso:UUID-do-evento`. UUID de evento deve ser gerado/persistido pelo serviço consumidor e reaproveitado na repetição; não aceitar segredo ou texto livre na chave. O conjunto fechado de tipos é candidato, a reconciliar com os contratos T05/T07/T10/T13.
- `scheduled_at` conserva a intenção original para deduplicação depois de alterar `run_after`. Reutilizar chave para horário de intenção diferente causa conflito.
- Retentar somente resultado `RETRY` explicitamente seguro; exceções não classificadas e resultados ambíguos são quarentenados como `OUTCOME_UNCERTAIN` sem log do texto da exceção. Exige estratégia de reconciliação e handlers idempotentes nas tarefas consumidoras; não garante exactly-once.
- Leases vencidos recuperáveis e fencing da finalização em transação. O handler roda fora de transação externa; deve verificar domínio e lease imediatamente antes do efeito externo. O limite de lease não interrompe um efeito em voo.
- A migration é exclusivamente aditiva. Não alterar triggers 0002/0004. Antes de rollback de schema, preservar fila; remover a tabela com registros pode perder tarefas pendentes. Preferir desabilitar o recurso e reverter código com schema expandido.

### Testes e limitações

- `python -m pytest -q -c /dev/null backend/tests/test_term_v2_outbox_policy.py`: 27 passed, reconfirmado antes da publicação (ambiente parcial, sem Django).
- `python -m compileall -q backend`: exit 0, apenas nos arquivos copiados/modificados do patch.
- `python -m pytest -q backend/tests/test_term_v2_outbox.py`: coleta interrompida com `ModuleNotFoundError: No module named 'django'` no ensaio anterior; não é RED funcional nem aprovação.
- Clone Git bloqueado por DNS; dois arquivos existentes foram reconstruídos dos blobs do GitHub e verificados por SHA Git antes das alterações. Não há checkout completo. O ambiente local usa Python 3.13.5, sem Django, PostgreSQL e Ruff exigidos no CI. Ainda não há evidência de migrations check, SQL real, regressões do aplicativo, build, segurança ou revisão independente deste patch.
- Revisão do diff antes da publicação: 12 arquivos previstos, sem alterações em workflows, dependências ou infraestrutura; finais de linha CRLF do modelo preservados. A verificação de whitespace considerou CRLF. CI do novo commit pendente.

## Status do plano

| Tarefa | Estado |
|---|---|
| T01 — Baseline, spikes e contratos | Parcial, baseline GREEN; gates tecnológicos/operacionais restantes abertos |
| T02 — Outbox persistente e interfaces | Fundação candidata escrita; 27 testes de política GREEN local; testes PostgreSQL pendentes |
| T03 — Modelos versionados | Pendente |
| T04 — Editor visual | Pendente (spikes anteriores não são integração) |
| T05 — Emissão e PDF original | Pendente |
| T06 — Assinaturas | Pendente |
| T07 — PDF final e artefatos | Pendente |
| T08 — Recusa, cancelamento e substituição | Pendente |
| T09 — Empréstimos | Pendente |
| T10 — Convites e lembretes | Pendente |
| T11 — Consulta e recuperação | Pendente |
| T12 — Migração legado | Pendente |
| T13 — Segurança/backup/operação | Pendente |
| T14 — Homologação integrada | Pendente |

Nenhum critério CA-TERM-01–28 é declarado concluído por este incremento isolado. T02 contribui para CA-TERM-08/12/13/14/25, mas faltam os fluxos consumidores e testes integrados. Nenhum dado real, credencial, serviço externo, deploy ou merge foi utilizado.

## Correção do CI da fundação T02 — 28/11/2026

- [Núcleo Patrimonial #46181267407](https://github.com/Miranda-txt/G.A.T.I/actions/runs/46181267407): RED no commit `1421eb6`, exclusivamente na etapa executada `ruff format --check`, com 1 arquivo a reformatar e 208 já formatados. O diagnóstico indica a quebra de linha da chamada `BigAutoField` na migration 0005. Ruff check e verificações anteriores aprovados; etapas Django, migrations, Pytest, cobertura e demais ensaios foram puladas, portanto não há evidência funcional desse run.
- [Segurança #46181267450](https://github.com/Miranda-txt/G.A.T.I/actions/runs/46181267450): GREEN.
- Correção: aplicar exatamente o diff emitido pelo Ruff na migration, sem alterar argumentos, operações, constraints, testes, dependências ou workflows. Comparação textual inversa confirma que não há outras alterações no código. Validação oficial de formatação e integração pendente de novo CI; não declarar T02 concluída. Sem merge, deploy ou ativação da feature flag.

## T02 — reforço de confiabilidade e consulta administrativa — 28/11/2026

Baseline `346d2a1`: [Núcleo Patrimonial GREEN](https://github.com/Miranda-txt/G.A.T.I/actions/runs/46182666266), [Segurança GREEN](https://github.com/Miranda-txt/G.A.T.I/actions/runs/46182666225); 421 aprovados, 2 ignorados, 1 aviso, 209 arquivos formatados, migration 0005 aplicada e ausência de drift de migrations. Os 36 testes da fundação estão incluídos nos 421.

### Incremento

- Lease conferido sob lock e relógio atualizado antes do despacho e da conclusão; handler continua fora de transação longa. Não é fencing de SMTP/R2: o handler deve revalidar o estado de negócio e a posse do lease imediatamente antes dos efeitos externos, e usar idempotência/reconciliação.
- NOTIFICACAO com lease expirado é colocada em FALHA/OUTCOME_UNCERTAIN sem replay automático; processamento pode ter ocorrido antes da interrupção. Retry explicitamente seguro continua permitido. Lote de quarentena limitado a 100 por claim, sem incluir tipos fora do filtro. Outros tipos recuperáveis exigirão handlers idempotentes homologados.
- `queue_snapshot(user, now, failure_limit=50, before_id=None)`: consulta somente leitura, autorização funcional de Admin existente, inclusive com flag desabilitada. Contagens por tipo/estado, idade da tarefa pronta mais antiga, leases expirados e paginação descendente por ID de falhas (máximo 100). Não retorna resource_id, dedupe_key, lease_id nem texto de exceção. Métricas são observações não atômicas, não SLO nem alerta automático. UI/HTTP ficam para T11; reenvio autorizado e reconciliação para T10/T13.
- Sem alterações de schema, dependências, workflows, APIs públicas ou infraestrutura. Flag permanece off e registro produtivo de handlers vazio.

### Evidência

- RED local: 6 falhas pela ausência de `lease_is_current`, 27 aprovados. GREEN local: 33/33 testes de política (`python -m pytest -q -c /dev/null backend/tests/test_term_v2_outbox_policy.py`). Compileall e git diff --check aprovados na cópia parcial. Quatro novos testes PostgreSQL escritos (quarentena, despacho vencido, RBAC/snapshot, retry explícito fora de transação); teste existente de conclusão tardia ajustado para distinguir os dois momentos do relógio. Não se afirma RED/GREEN desses testes: coleta local bloqueada por ausência de Django. CI novo pendente; Ruff oficial indisponível localmente. Quatro blobs de código/testes conferidos por SHA Git contra cópia local. Revisão própria sem revisor independente.

### Ruling

Preferir falha conservadora ao replay automático de SMTP: pode exigir reconciliação manual de uma tarefa que não chegou a enviar; reduz duplicação de envio cujo resultado é desconhecido. Consulta administrativa é contrato interno, não uma tela completa. T02 permanece em validação até CI novo; T01 e gates externos continuam abertos; nenhuma autorização de produção presumida.

## T03 — checkpoint parcial recuperável — 29/11/2026

Base `5169b9b`: ambos os workflows GREEN, 431 testes aprovados, 2 ignorados, 1 aviso, 209 arquivos formatados, sem drift de migrations ([núcleo](https://github.com/Miranda-txt/G.A.T.I/actions/runs/46183422384), [segurança](https://github.com/Miranda-txt/G.A.T.I/actions/runs/46183422394)). Esta evidência é da T02, não da T03.

Por solicitação expressa, publicar somente os três arquivos da T03 efetivamente recuperados do armazenamento Git, com SHAs dos blobs conferidos na sessão anterior e conteúdo relido nesta sessão:

- `models.py`: `225d1dca317097c7765106296da8a4750290a117`, modelo de versões, classificação, padrão e vínculo opcional com Termo.
- `0006_model_version_schema.py`: `945d3d4cc34d883adf83638c5957040005affbc1`, expansão de schema sem migração de dados históricos.
- `0007_model_version_guards.py`: `064b9aaa5ad07dcecc2b5ad70d73c768b5c92719`, triggers PostgreSQL de governança e bloqueio da emissão V2 até T05; preserva trigger legado 0004.

Limitação de recuperação: os seis demais arquivos anteriormente relatados (política, serviços, camada REST e testes) não estão presentes nos anexos ou filesystem desta sessão e seus blobs não puderam ser identificados. Não foram reconstruídos nem incluídos neste commit. O resultado histórico de 51 testes locais não constitui evidência verificável do novo commit; não foi reexecutado nesta sessão. Validação de schema, triggers, formatação, regressão e segurança depende do novo CI. Revisão documental e leitura dos blobs, sem revisor independente. T03 continua parcial; CA-TERM-01 a 04 não homologados. Nenhuma rota V2 ativada, nenhuma alteração de dependências, flag permanece off. Não executar migration em produção, fazer merge ou deploy. A T04 continua pendente.
