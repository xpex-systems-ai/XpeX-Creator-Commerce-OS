# Auditoria completa — XpeX Creator Commerce OS

**Data de corte:** 2026-08-06  
**Modo:** revisão estática de arquitetura (sem alteração de runtime)  
**Escopo:** monorepo, frontend, backend, persistência, autenticação/autorização, APIs, integrações, segurança, performance, escalabilidade e CI/CD.

## 1. Sumário executivo

O produto é um **monólito modular TypeScript** derivado da plataforma Postiz. O workspace reúne Next.js 16/React 19, dois processos NestJS (API e orquestrador), extensão, SDK e bibliotecas compartilhadas. PostgreSQL/Prisma mantém dados transacionais; Redis sustenta rate limit e infraestrutura auxiliar; Temporal executa workflows. O domínio XpeX Commerce já possui UI própria, API autenticada e oito modelos Prisma, porém ainda opera por padrão em `localStorage`, com backend opt-in e fallback local.

**Conclusão:** a base é adequada para evolução incremental, mas ainda não está pronta para ampliar ingestão automatizada ou IA em produção sem antes resolver governança de migrações, testes, consistência entre armazenamento local/backend, autorização por capacidade, observabilidade de domínio e limites de entrada/saída. Não é recomendada uma decomposição prematura em microserviços; primeiro deve-se tornar o módulo XpeX um bounded context explícito dentro do monólito.

### Classificação consolidada

| Área | Estado | Evidência/impacto |
|---|---|---|
| Isolamento multi-tenant XpeX | Bom, com ressalvas | Consultas filtram `organizationId` e relações são verificadas no serviço; falta teste automatizado de isolamento. |
| Autenticação | Razoável | JWT é verificado e usuário/organização são recarregados do banco. Cookies seguros dependem de configuração. |
| Autorização | Alto risco | O controller XpeX é autenticado, mas não expressa permissões por operação ou papéis do domínio. |
| Persistência | Alto risco | O schema tem bons índices iniciais, porém o repositório não contém histórico de migrations e oferece `db push --accept-data-loss`. |
| Qualidade/testes | Crítico | Não foram encontrados arquivos `*.spec.ts`/`*.test.ts(x)` no código de aplicação; o pipeline de build não substitui testes. |
| Segurança de entrada | Médio/alto | DTOs têm limites e URLs aceitam só HTTP(S), mas o `ValidationPipe` global não usa `whitelist`/`forbidNonWhitelisted`; há vários sinks HTML fora do XpeX. |
| Operação frontend | Alto risco | Fallback automático ao `localStorage` pode criar split-brain, perda de rastreabilidade e dados pessoais em armazenamento acessível a scripts. |
| Escalabilidade | Razoável | Redis e Temporal já existem; faltam contratos de eventos, idempotência e quotas por integração. |
| CI/CD | Alto risco | Build e CodeQL existem, mas lint não bloqueia, testes não rodam, versões de Node divergem e deploy usa imagens/tags mutáveis em pontos. |

## 2. Mapa completo da arquitetura

```text
Navegador
 ├─ Next.js App Router :4200
 │   ├─ produto Postiz autenticado
 │   └─ /xpex-commerce (surface standalone; localStorage por padrão)
 ├─ extensão Chrome/Vite
 └─ SDK/API pública
        │ cookies/JWT + proxy /api
        ▼
NestJS API :3000
 ├─ controllers → services → repositories/Prisma
 ├─ AuthMiddleware + PoliciesGuard + ThrottlerGuard
 ├─ uploads local ou S3/R2
 ├─ provedores sociais/OAuth, Stripe, e-mail, short links, IA/MCP
 └─ XpeXCommerceController → XpeXCommerceService → Prisma
        │
        ├─ PostgreSQL (dados Postiz + XpeX)
        ├─ Redis (rate limiting/cache/coordenação)
        └─ Temporal → Orchestrator/Workers → integrações externas
```

### 2.1 Frontend

- `apps/frontend` é um Next.js App Router, com surface principal agrupada em rotas autenticadas e uma árvore independente em `/xpex-commerce`.
- O XpeX possui páginas para produtos, campanhas, creators, leads, criativos, links, atribuição, métricas, performance, importação e diagnóstico de deploy.
- O estado XpeX é centralizado por um hook, mas mantém dois modelos paralelos: tipos de UI em português e entidades backend em enums/nomes técnicos. O `backend-client.ts` acumula transporte, tradução de status e mapeamento de entidades.
- A surface standalone usa layout próprio e é predominantemente CSR: hooks, formulários e `localStorage` impedem que os fluxos de operação aproveitem SSR. Isso é aceitável para um console interno, mas exige skeletons, tratamento de hidratação e mensuração de bundle.
- O design usa Tailwind/SCSS e componentes locais XpeX, enquanto o restante do produto também utiliza componentes próprios e Mantine. Não há pacote formal de design system com tokens, catálogo e testes visuais.

### 2.2 Backend e API layer

- `apps/backend` é NestJS. O `ApiModule` registra controllers e aplica `AuthMiddleware` a um conjunto explícito, incluindo XpeX.
- A arquitetura geral usa controllers no app e services/repositories nas bibliotecas. O XpeX é exceção parcial: controller e service residem juntos em `apps/backend`, e o service acessa `PrismaService` diretamente, sem repository/port de domínio.
- O XpeX expõe diagnóstico, listagem, leitura, criação e mudança de status para produtos, campaigns, creators, leads, link plans e creative briefs. Performance reports e compliance checks existem no schema, mas não têm API equivalente.
- Não há paginação nos endpoints de lista. Todas as listas usam `findMany` completo ordenado por criação, o que cresce linearmente em memória, transferência e renderização.
- Atualizações usam chaves compostas lógicas (`id` + `organizationId`) e criações validam ownership das referências. Essa defesa multi-tenant deve permanecer obrigatória em todas as futuras rotas.

### 2.3 Banco de dados

- Prisma 6.5/PostgreSQL é o sistema transacional. O schema XpeX contém Product, Creator, Campaign, Lead, LinkPlan, CreativeBrief, PerformanceReport e ComplianceCheck.
- Todos os modelos XpeX carregam `organizationId`; os índices cobrem tenant, status, data e FKs comuns. `LinkPlan` garante slug único por organização.
- Há relações diretas com Organization, User, Post e Media, favorecendo consistência dentro do monólito.
- Campos como `channels`, `metricsJson`, `insightsJson` e `findingsJson` são `String`, não `Json`; isso enfraquece validação, indexação e evolução de schema.
- Não existe diretório de migrations versionadas no caminho Prisma. Os scripts operacionais usam `prisma db push`, inclusive com `--accept-data-loss`, o que impede rollback/auditoria confiável.
- As relações não declaram deliberadamente políticas `onDelete`/`onUpdate`; a estratégia de retenção e deleção de tenant precisa ser documentada e testada.

### 2.4 Autenticação e autorização

- O middleware obtém JWT de cookie/header, valida assinatura, recarrega o usuário, verifica ativação e resolve uma organização pertencente ao usuário. Claims sensíveis não são confiados diretamente.
- Cookies recebem `secure`, `httpOnly` e `sameSite: none` quando `NOT_SECURED` não está ativo. A segurança, portanto, depende fortemente de configuração e HTTPS.
- O `PoliciesGuard` é global, porém o controller XpeX não declara capacidades específicas de leitura/escrita/aprovação. Autenticação de membro não deve equivaler a autorização irrestrita.
- O modo standalone pode liberar a página sem login, mas a API continua autenticada. Essa separação é coerente apenas enquanto dados locais forem demonstração explícita e não dados pessoais/operacionais reais.

### 2.5 Integrações e serviços

- Integrações sociais abrangem diversos providers OAuth/API; há Stripe, S3/R2, Resend/Nodemailer, encurtadores, OpenAI/LangChain/Mastra/MCP, analytics e webhooks.
- Temporal já fornece base para trabalhos longos/reexecutáveis; Redis fornece armazenamento compartilhado para throttle e pode apoiar locks/filas leves. O Opportunity Engine deve preferir Temporal para workflows duráveis e não executar ingestão/classificação dentro de requests HTTP.
- A quantidade de dependências no `package.json` raiz aumenta o blast radius e dificulta ownership. Dependências deveriam migrar para os packages consumidores, com fronteiras verificáveis.

### 2.6 Deploy e runtime

- Desenvolvimento via Docker Compose provisiona PostgreSQL, Redis, Temporal, Elasticsearch e UIs administrativas.
- Produção suporta imagem agregada, Railway e processos frontend/backend/orchestrator. O desenho atual escala processos separadamente, mas ainda compartilha banco, schema e release.
- Sentry está integrado no backend e frontend; faltam SLIs/SLOs específicos de XpeX (latência, falhas de importação, backlog, custo por fonte e freshness).

## 3. Qualidade do código

### Achados

1. **Ausência de testes de aplicação (crítico).** A busca por padrões Jest/Vitest não encontrou testes. Mudanças em auth, tenancy, status e importação não têm rede de segurança.
2. **Arquivos excessivamente grandes (alto).** Existem componentes/services com 900–1.300+ linhas, incluindo calendar, editor, media e posts; isso eleva complexidade cognitiva e conflitos.
3. **XpeX excessivamente compactado (médio).** Service, client e páginas concentram muitas operações em linhas longas, dificultando revisão, cobertura e rastreamento de erros.
4. **Mapeamento duplicado de modelos (alto).** Status, nomes e estruturas são traduzidos manualmente entre local e backend. Há conversões com perda semântica (`Vencedor`/`Aprovado` → `ACTIVE`) e placeholders em lugar de relações carregadas.
5. **Acoplamento ao Prisma (médio).** O XpeX service mistura regras de negócio, sanitização e persistência. Isso impede testes unitários simples e futura troca por filas/read models.
6. **Potencial código/documentação morta (médio).** O README da rota afirma que ela é placeholder não registrada, mas controller/service estão registrados. Documentação divergente é risco operacional.
7. **Imports não utilizados/duplicações não quantificados.** O ESLint deve detectar parte disso, mas a auditoria não confirma limpeza enquanto o job continuar não bloqueante e não houver ferramenta de clone detection.

### Refatorações recomendadas

- Criar `XpexCommerceModule` com application services/use cases, domain policies e repository interfaces; manter Prisma adapter no monólito.
- Gerar/compartilhar contrato OpenAPI ou schemas Zod em vez de duplicar tipos e conversões ad hoc.
- Separar `backend-client` em transport, serializers e resource clients; padronizar `ApiResult`, erro estruturado e correlation ID.
- Extrair páginas XpeX em feature folders (`products`, `campaigns`, `leads`) e limitar componentes containers; preservar componentes puramente visuais.
- Adotar análise de dependências/arquivos mortos (`knip`), clone detection (`jscpd`) e limites de complexidade no CI, inicialmente em baseline para não bloquear todo o legado.

## 4. Segurança

### Controles positivos observados

- Não foram encontrados padrões de chaves privadas/tokens comuns nos arquivos rastreados; `.env.example` contém placeholders.
- Prisma usa APIs parametrizadas, sem ocorrência identificada de raw SQL na revisão; o risco clássico de SQL injection no XpeX é baixo.
- DTOs XpeX limitam comprimento/faixa, status usam allowlist e URLs aceitam somente HTTP/HTTPS.
- Uploads verificam magic bytes, tipos permitidos, tamanho e normalizam nome; storage suporta local/R2.
- Rate limit global usa Redis, adequado para múltiplas réplicas.
- Acesso XpeX é filtrado por organização no service e o middleware recarrega identidade do banco.

### Problemas e recomendações

| Severidade | Problema | Risco | Recomendação técnica |
|---|---|---|---|
| Crítica | Zero testes de autorização/tenant | IDOR/regressão pode expor dados entre organizações | Criar testes e2e com dois tenants para cada read/write/status e referência cruzada. |
| Alta | Sem RBAC/capabilities explícitas no XpeX | Qualquer membro autenticado pode alterar pipeline | Definir `commerce:read`, `commerce:write`, `commerce:approve`, `commerce:admin`; aplicar decorators/guard e auditar decisões. |
| Alta | Dados operacionais/contatos em `localStorage` | Qualquer XSS no origin lê dados; sem retenção/auditoria | Restringir modo local a dados sintéticos; não persistir PII; migrar produção ao backend e criptografar campos sensíveis conforme ameaça. |
| Alta | Fallback silencioso backend → local | Split-brain, ação não sincronizada, falsa sensação de sucesso | Tornar fallback read-only ou exigir confirmação; usar outbox local explícita, idempotency key e reconciliação visível. |
| Alta | `ValidationPipe` sem `whitelist` e `forbidNonWhitelisted` | Campos extras atravessam DTO e futuros spreads podem causar mass assignment | Ativar ambos após inventário de compatibilidade; proibir `any`/spread de DTO na persistência. |
| Alta | Sinks `dangerouslySetInnerHTML` no produto legado | XSS compromete cookies/`localStorage` no mesmo origin | Sanitizar no último ponto antes do render com política central; adicionar CSP sem `unsafe-inline` progressivamente e testes de payload. |
| Média/alta | URL XpeX valida protocolo, não destino | Futuro fetch server-side pode virar SSRF | Para qualquer ingestão, resolver DNS, bloquear IPs privados/link-local/loopback, limitar redirects e revalidar cada hop. Não reutilizar apenas `sanitizeExternalUrl`. |
| Média | CSRF não aparece como controle dedicado | Cookies cross-site com credenciais podem autorizar mutações | Exigir Origin/Referer confiável e token CSRF ou cookies same-site compatíveis; nunca aceitar state-changing GET. |
| Média | Rate limit único por hora | Não protege endpoints caros ou bursts | Criar limites por rota, tenant, usuário e fonte; quotas/circuit breakers para IA e integrações. |
| Média | Upload de vídeo até 1 GB em memória/interceptor | DoS de memória e custo | Streaming direto/presigned upload, limite no proxy e storage, scan assíncrono, quarantine e lifecycle. |
| Média | Secrets dependem de env vars amplas | Vazamento/rotação difícil | Secret manager por ambiente, escopo mínimo, rotação, detector no pre-commit/CI e inventário de owners. |

**Nota:** ausência de um padrão de segredo na busca estática não comprova ausência em histórico Git, artefatos, logs ou ambientes. Executar Gitleaks/TruffleHog com histórico completo e revisar configurações do provedor.

## 5. Performance

### Backend/banco

- Endpoints XpeX de lista precisam de cursor, `take` máximo, seleção de campos e filtros indexados. Hoje carregam todos os registros do tenant.
- Índices `(organizationId, status/createdAt/FK)` são uma boa base. Validar com `EXPLAIN (ANALYZE, BUFFERS)` usando volume representativo antes de criar mais índices.
- `getDiagnostics` executa contagens sequenciais; se usado por health polling, gera carga desnecessária. Separar liveness de readiness e cachear diagnóstico funcional.
- Evitar N+1 quando nomes relacionados substituírem IDs na UI: usar include/select controlado ou read model, não requests por linha.
- JSON armazenado como String impede consultas eficientes. Migrar para `Json` apenas com contratos versionados e índices GIN em queries comprovadas.

### Frontend

- A surface XpeX importa client state amplo em várias páginas; medir chunks com analyzer. Lazy-load de editores, gráficos, canvas, wallet e SDKs de integrações deve ser por rota/feature.
- Tabelas/listas devem paginar/virtualizar. Estado global deve usar selectors para evitar renderizações de toda a árvore.
- O console operacional pode permanecer CSR; páginas públicas/landing podem usar SSR/SSG. Não introduzir SSR indiscriminadamente para dados altamente interativos.
- Aplicar SWR/cache apenas a GETs com chave por tenant e invalidar após mutações. Dados de auth/diagnóstico não devem ser cacheados publicamente.
- Estabelecer budgets: JS inicial por rota, LCP/INP/CLS, p95 da API, heap do worker e tamanho de upload.

## 6. Escalabilidade e arquitetura-alvo

### Avaliação

- **Separação de módulos:** apps estão separados, mas o XpeX ainda é feature acoplada ao `ApiModule` e Prisma global.
- **Domínios:** Commerce, Publishing, Identity, Billing, Integrations e AI são domínios reconhecíveis, porém seus contratos não são formalizados.
- **Microservices readiness:** Temporal/Redis/processos separados ajudam, mas banco/schema compartilhado, imports por alias e pacote de dependências raiz impedem extração segura hoje.
- **Workers/queues:** Temporal é apropriado para ingestão, classificação e geração assistida, com retries/durabilidade. Eventos curtos podem usar outbox + broker no futuro, apenas se demanda justificar.

### Arquitetura-alvo incremental

1. Monólito modular com `XpexCommerceModule` dono de tabelas, use cases e eventos.
2. API REST versionada, paginada e idempotente; DTO externo distinto do modelo Prisma.
3. Transactional outbox na mesma transação das mudanças de estado.
4. Temporal workflows para conectores, classificação e proposta; activities pequenas, idempotentes e com timeouts.
5. Read models/materialized views para dashboards e performance.
6. Extração de serviço somente quando houver ownership independente, perfil de escala distinto ou isolamento regulatório — nunca apenas por tamanho do código.

## 7. Frontend, UX e acessibilidade

- A componentização XpeX fornece shell, cards e avisos reutilizáveis, mas os formulários locais e páginas monolíticas devem virar componentes semânticos testáveis.
- Consolidar tokens de cor, tipografia, spacing, estados e focus em um pacote de design system; documentar com Storybook ou equivalente.
- Garantir navegação por teclado, foco visível, skip links, landmarks, labels ligados aos inputs e anúncio de erros/notices por `aria-live`.
- Botões icon-only precisam de nome acessível; contraste deve ser medido em estados default/hover/disabled.
- Testar breakpoints reais e zoom 200/400%; grids responsivos não garantem usabilidade de tabelas nem touch targets.
- O fallback deve comunicar claramente origem, sincronização e durabilidade dos dados; “backend indisponível” não pode parecer persistência bem-sucedida.

## 8. Backend

- Controllers devem permanecer finos, com validação, autorização e delegação. O XpeX atende parcialmente, mas linhas compactas e ausência de decorators de política reduzem auditabilidade.
- Services de aplicação devem controlar transações, ownership e state machine. Status não deve ser apenas enum aceito: transições inválidas precisam ser rejeitadas por política.
- Repositories devem encapsular scopes por tenant para tornar impossível esquecer `organizationId`; preferir APIs como `repo.forTenant(orgId)`.
- Respostas de erro precisam de código estável, mensagem segura, request ID e detalhes validáveis. Não retornar erros de provider diretamente.
- Toda mutação futura de Opportunity deve aceitar idempotency key e produzir audit log append-only com ator, fonte, versão do modelo/prompt e decisão humana.

## 9. CI/CD

### Achados

- Build GitHub Action instala dependências e compila os apps principais.
- CodeQL analisa JavaScript/TypeScript, mas não está configurado para `pull_request` no workflow revisado.
- ESLint executa apenas backend/frontend, usa Node 20 apesar do projeto exigir Node 22, instala via npm em workspace pnpm, referencia `.eslintrc.json` enquanto existe configuração flat na raiz, e usa `continue-on-error: true`. Portanto não é quality gate.
- O script raiz `test` existe, porém não há testes e o workflow de build não o executa.
- Actions e imagens deveriam ser pinadas por SHA/digest onde supply-chain exigir; tags `latest` tornam releases não reprodutíveis.

### Pipeline mínimo obrigatório

1. Install congelado: Node/PNPM alinhados + `pnpm install --frozen-lockfile`.
2. Typecheck e lint bloqueantes em todos os workspaces.
3. Unit + integration + e2e, com PostgreSQL/Redis efêmeros e relatório de cobertura por código novo.
4. `prisma validate`, verificação de migration drift e deploy de migrations em ambiente temporário.
5. SAST/CodeQL em PR, secret scan, dependency/license scan e SBOM.
6. Build de artefato único, assinatura/proveniência, promoção do mesmo digest entre ambientes.
7. Preview/ephemeral smoke tests, migration expand/contract, canary e rollback documentado.

## 10. Opportunity Engine — pontos de integração (planejamento somente)

### Boundary proposto

```text
Source Connector → Raw Opportunity → Normalize/Dedupe → Policy/Consent
 → Score/Classify → Human Review → Proposal Draft → Approval → Export/Action
```

### Integrações recomendadas

- **API:** novo módulo `/opportunities`, não rotas dentro de products/leads. Controllers apenas comandam ingestão manual, consulta, review e aprovação.
- **Banco:** tabelas próprias `OpportunitySource`, `Opportunity`, `OpportunityEvidence`, `OpportunityScore`, `ProposalDraft`, `ReviewDecision` e `IngestionRun`, todas tenant-scoped. Referenciar Product/Campaign/Creator por IDs opcionais, sem copiar ownership.
- **Workers:** um Temporal workflow por source/run; activities para fetch, normalize, dedupe, policy check, scoring e drafting. Search attributes devem carregar tenant/source/status, nunca PII/secrets.
- **Eventos:** `opportunity.discovered`, `.classified`, `.review_requested`, `.approved`, `.rejected`; versionados e publicados via outbox.
- **IA:** provider atrás de port; prompt/model/version e evidências persistidos; saída validada por schema; redaction antes do provider; custo/token/latência medidos; nenhuma proposta enviada sem aprovação humana.
- **Segurança:** connectors com credencial por tenant no secret manager, egress allowlist, SSRF defense, quotas, ToS/licença da fonte e registro de consentimento/base legal.
- **Frontend:** feature folder independente, inbox paginada, explicabilidade de score, comparação de evidências e trilha de aprovação. Não reutilizar o fallback local para oportunidades reais.

### Contratos essenciais antes de implementar

1. Canonical source record com `source`, `externalId`, `observedAt`, `contentHash`, `rawPayloadRef` e provenance.
2. Unique key `(organizationId, sourceId, externalId)` e idempotency por ingestion run.
3. Score versionado (`policyVersion`, `modelVersion`, features, confidence, explanation).
4. Estados e transições explícitos; aprovação e execução são comandos separados.
5. Retenção, exclusão, reprocessamento e direito de auditoria definidos antes de armazenar PII.

## 11. Roadmap priorizado de refatoração

### P0 — 0–2 semanas: impedir regressões

- Congelar contrato XpeX atual e criar testes e2e de auth/tenant/ownership/status.
- Remover `--accept-data-loss` de rotinas normais; introduzir baseline e migrations versionadas.
- Tornar lint/typecheck/test gates bloqueantes e alinhar Node/PNPM.
- Classificar dados locais e impedir PII no modo demo; desabilitar fallback silencioso em produção.
- Ativar secret scan, revisar XSS sinks e definir CSRF/CSP baseline.

### P1 — 2–6 semanas: modularizar sem quebrar

- Extrair `XpexCommerceModule`, repositories tenant-scoped e state machines.
- Paginar APIs/listas, criar contrato OpenAPI e eliminar mapeamentos com perda.
- Adicionar capabilities e audit log.
- Criar migrations expand/contract e smoke test em preview.
- Instrumentar SLOs, tracing e dashboards XpeX.

### P2 — 6–12 semanas: escala operacional

- Outbox transacional, idempotência e read models de métricas.
- Upload direto/streaming e políticas de storage/lifecycle.
- Bundle budgets, lazy loading e virtualização.
- Testes de carga/soak, restore de backup e chaos de integrações.
- Mover dependências para packages donos e aplicar regras de boundaries.

## 12. Roadmap de escalabilidade

| Horizonte | Capacidade | Critério de saída |
|---|---|---|
| Agora | Monólito modular horizontal | API stateless, Redis compartilhado, paginação, migrations e SLOs. |
| Próximo | Async durável | Temporal idempotente, outbox, retry/DLQ operacional e backpressure. |
| Crescimento | Read scaling | Read models, cache por tenant, métricas agregadas e replica apenas se query justificar. |
| Escala alta | Extração seletiva | Serviço extraído tem owner, contrato/eventos, dados e perfil de escala claros; zero acesso cruzado direto ao schema. |

## 13. Roadmap do Opportunity Engine

1. **Discovery:** catálogo de fontes autorizadas, DPIA/LGPD, termos, quotas e canonical schema.
2. **Foundation:** módulo, migrations, RBAC, audit/outbox, idempotência e observabilidade — sem connector externo.
3. **Pilot:** um connector sandbox/manual, normalização/dedupe e inbox humana.
4. **Classification:** scoring determinístico primeiro; IA em shadow mode com avaliação offline e custos.
5. **Assistance:** drafts versionados, evidências/citações, guardrails e aprovação humana obrigatória.
6. **Scale:** múltiplas fontes, scheduling/backpressure, circuit breakers, reprocessing e SLOs por source.
7. **Optional extraction:** somente após métricas demonstrarem necessidade de isolamento de escala/compliance.

## 14. Registro de riscos

| ID | Risco | Prob. | Impacto | Owner sugerido | Mitigação |
|---|---|---:|---:|---|---|
| R1 | Regressão multi-tenant | Média | Crítico | Backend/Security | Testes de dois tenants + repository scope. |
| R2 | Perda/drift de schema | Alta | Crítico | Platform/Data | Migrations, backup/restore, expand/contract. |
| R3 | Split-brain local/backend | Alta | Alto | Frontend/Product | Sem fallback silencioso; reconciliação/idempotência. |
| R4 | XSS lê estado local | Média | Alto | Frontend/Security | Sanitização, CSP, remoção de PII local. |
| R5 | Custos/abuso de IA/API | Alta | Alto | AI/Platform | Quotas, budgets, circuit breaker, approval. |
| R6 | Backlog de workers | Média | Alto | Platform | SLO de fila, backpressure, autoscaling, DLQ. |
| R7 | Deploy não reprodutível | Média | Alto | DevOps | Digest pinning e artifact promotion. |
| R8 | Decisão automática sem evidência | Média | Crítico | Product/Legal | Provenance, explicabilidade e human-in-the-loop. |

## 15. Critérios para evolução sem quebra

- Characterization tests antes de refatorar e consumer contract tests antes de alterar API.
- Mudanças de banco sempre backward-compatible: expandir, backfill observável, trocar leitura/escrita e só depois contrair.
- Feature flags server-side por tenant, rollout canary e kill switch para connectors/IA.
- Dual-read apenas para comparação; dual-write somente com idempotência, outbox e reconciliação.
- Observabilidade deve preceder rollout: request/workflow ID, métricas, trace e audit trail.
- Nenhuma automação do Opportunity Engine deve publicar, contatar ou gastar verba sem aprovação explícita e política registrada.

## 16. Limitações desta auditoria

Esta revisão é estática e pontual. Não incluiu pentest, DAST, execução contra ambiente publicado, inspeção de secrets do provedor, análise do histórico Git completo, `EXPLAIN` em base representativa, load/soak test, profiling de heap, medição Lighthouse/axe ou bundle analyzer. As conclusões de performance e vulnerabilidade são hipóteses de engenharia priorizadas; devem ser validadas pelos checks propostos antes de decisões irreversíveis.
