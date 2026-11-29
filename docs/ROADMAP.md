# Roadmap de desenvolvimento

Trabalhar em branches pequenas, com testes, revisão e dados sintéticos. Nunca publicar evidências de contas ou bases de dados. O repositório é atualmente público; não contém as capturas históricas.

## P1 — migração jogável

- [ ] Validar no Etervale real o patch de peso/vitais: plan + apply numa cópia nova, sem ultrapassar MaxWeight; testar com e sem overflow e com armazém cheio. Verificar `Destination`, `relocated`, IDs, aging, pontos e gold; entrar, correr, sair e voltar a entrar. Não assumir que o excesso de peso foi a causa comprovada.
- [ ] Teste de integração nativo automatizado com catálogo sintético (carga abaixo/acima do limite, segundo inventário, armazém cheio, rollback de registo, aging, pontos livres, persistência). Não copiar assets/DB privados para CI.
- [ ] Rever os 18 registos pendentes da migração de referência (8 nomes divergentes, 6 sem definição regular, 2 specs de equipamentos, 2 registos incompletos/espelho); 2 bloqueios adicionais de metadados do armazém. Catálogo real necessário; não substituir por aproximações silenciosas.
- [ ] Recuperar specs dos 34 sheltoms recriados sem spec; confirmar máscaras com evidência visual. Não extrapolar máscaras Summit.
- [ ] Verificar variantes, mixing, contagens, aging não confirmado, quest/skills e temporizadores; distinguir perda aceite de dado desconhecido.

## P2 — cobertura e segurança

- [ ] Completar armazém e distribuidor com novas evidências autorizadas, sem tráfego de autenticação.
- [ ] Vários personagens por conta, associação explícita do armazém, testes com capturas independentes.
- [ ] Validação do esquema universal e relatório de cobertura por campo; importação idempotente/atómica em staging e auditoria pós-importação.
- [ ] Separar perfil de origem do adaptador destino e documentar compatibilidade por versão.

## P3 — utilização

- [ ] Interface gráfica de revisão de backups, mapeamentos e plan/apply; sem login automático na origem.
- [ ] Empacotamento, CI com fixtures sintéticas, releases e changelog.

A primeira correção proposta usa regras de peso e armazenamento nativas do Etervale. Não modifica o motor do jogo, não aloca atributos e não altera uma base existente. O SDK .NET e catálogo real não estão disponíveis no ambiente de preparação; a compilação e teste de integração local continuam obrigatórios.


## Progresso do patch de recuperação

- Patch de peso compilado no Fedora (.NET 10); execução plan/apply e teste em jogo ainda pendentes. Novo auditor read-only compara a gravação com o relatório nativo.
- Relatório de revisão por registo: candidatos bilingues, equivalências de código/nome, masks confirmadas e conflitos, aprovação individual explícita.
- Reanálise de capturas disponíveis: um fragmento de armazém compatível; 50 records completos e 500 bytes do seguinte. O prefixo parcial agora preserva 26 campos candidatos; 22 ausentes continuam ausentes. O fragmento seguinte é opaco e não foi interpretado. Gold desconhecido.
- Distribuidor: observação histórica de 6/48 entradas, sem novo perfil binário confirmado; anexação de páginas transcritas e verificadas por hash, sem misturar snapshots. Faltam páginas e confirmação dos campos.
- Nenhuma nova equivalência definitiva, máscara ou prémio foi aprovado por falta de catálogo real completo e tooltips adicionais. A nova auditoria e revisão são ferramentas para avançar nestes pontos, não declaração de migração completa.

## Revisão de evidências visuais (patch seguinte)

- [x] Separar contador UI, stacks visíveis e soma de quantidades; sobreposições deduplicadas por posição, cobertura visual por confirmação do operador, regressão do formato anterior.
- [x] Cruzar fingerprints de tooltips com registos completos; recusar correspondências ambíguas; produzir evidência por instância, sem inferir automaticamente a máscara de toda a família.
- [x] Rever stacks do distribuidor contra o catálogo, sem alterar o importador nativo nem criar prémios.
- [ ] Confirmar semântica do contador e protocolo binário do distribuidor; validação do catálogo e entrega nativa de prémios com regras de expiração, sem reiniciar temporizadores.
- [ ] Rever as propostas privadas na base real, compilar plano, validar peso e vitais e testar a nova conta. Armazém binário continua parcial; nenhuma fotografia recente substitui automaticamente o gold da captura anterior.

## Auditoria de especialização e decisões de migração

- [x] Gerar propostas por evidência direta, separando inferência por máscara (opt-in); verificar mapa anterior ao aplicar.
- [x] Reportar máscara nativa efetiva em cada registo pronto e verificar agregados persistidos por código, aging e spec. Compatibilidade de leitura com relatórios v1; testes Python sintéticos.
- [ ] Compilar adaptador v2 e executar plan/apply no catálogo local real. Aprovar explicitamente aliases de equipamento com recriação aproximada; manter consumíveis/teleportes e variantes sem prova funcional por resolver. O mapa experimental pode perder specs ainda desconhecidas.
- [ ] Distribuidor: apenas revisão de catálogo e preservação de stacks; verificar se existe infraestrutura de recompensas pendentes na versão Etervale usada e, se necessário, desenvolver suporte nativo separado antes da importação, com testes de validade e idempotência. Não reutilizar os starter gifts.
