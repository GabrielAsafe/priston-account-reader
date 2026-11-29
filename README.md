# Priston Account Reader

Leitor offline para preservar personagens próprias do Priston Reloaded e recriá-las num servidor Etervale local autorizado. O formato portátil `priston.universal/1` é independente do Etervale; a integração C# é opcional. Não comunica com o servidor oficial, não recolhe senhas de origem, não automatiza o login e não contorna anticheat.

**Estado:** Reader v11 consolidado em Git, com ferramentas de diagnóstico e arranque. Uma migração parcial foi compilada e executada no Fedora com o catálogo real (1 631 definições); login no cliente confirmado. Num caso de teste foram aceites 136 de 154 registos, aging +10/+11, nível 122 e tier interna 4. A corrida foi afetada possivelmente por excesso de peso; não foi confirmada a causa. Ainda não foram validados todos os itens dentro do jogo, persistência após relogin ou equivalência exata de especializações.

## 1. Requisitos

- Python 3.10+ (biblioteca standard), Git; Wireshark para guardar capturas de jogo autorizadas.
- Para importação: clone local de [Etervale](https://github.com/GabrielAsafe/Etervale), SDK .NET 10, assets instalados e catálogo SQLite inicializado conforme README do Etervale. PostgreSQL não suportado pelo adaptador.
- Guarda capturas e exports apenas em `private/` ou `work/`. Nunca faças commit de PCAP, backups, hashes de senha, screenshots, mapeamentos pessoais ou DB. Não é necessário capturar login.

```bash
python3 -m unittest discover -s tests -v
mkdir -p private work
chmod 700 private work
umask 077
```

## 2. Capturar e exportar offline

Utiliza apenas capturas próprias de gameplay já existentes, obtidas com autorização. Captura a entrada no mundo, abertura das mochilas, status, skills e, separadamente, o armazém. Termina a captura e transfere os PCAPNG para o computador de trabalho. Não uses capturas de autenticação; não é necessário fornecer credenciais antigas. Indica o IPv4 do cliente **na captura**, não o IP atual.

Ajusta os nomes/caminhos seguintes. Cada saída deve ser nova; não há sobrescrita automática.

```bash
CLIENT_IP='192.0.2.10' # substituir pelo IPv4 real na captura
python3 priston.py backup private/game.pcapng \
  --client "$CLIENT_IP" --out work/backup
python3 priston.py mostrar work/backup/account.json
python3 priston.py armazem private/warehouse.pcapng \
  --client "$CLIENT_IP" --out work/warehouse
```

A deteção usa registos de personagem reconhecidos, não IDs de conta. `--name NomePersonagem` é filtro opcional. A porta e o perfil RC 3.00 são específicos das capturas estudadas; outras versões podem não funcionar. O armazém pode estar incompleto e o gold desconhecido. O Reader produz JSON, CSVs, proveniência e hashes de ficheiros; não inventa os campos ausentes.

### Reutilizar o trabalho já realizado (v11)

Não é preciso recapturar nem reexportar se já existe um backup universal. Copia o teu `minha-conta-com-armazem.json` para `private/universal.json` e o `mapping-etervale-teste-sem-spec.json` para `private/mapping.json`. Esses ficheiros não fazem parte do Git. Se tens o backup validado v7 em vez do universal, usa `validation-v7/account.json` da tua cópia privada antiga e o `validation-v10/warehouse.json` correspondente. A validação visual histórica não é automaticamente herdada por capturas novas.

## 3. Converter para formato universal

```bash
CHAR='NomePersonagem' # nome exato no backup
python3 priston.py universal work/backup/account.json \
  --character "$CHAR" --out private/universal.json
```

Se o armazém pertence à conta por confirmação do operador, utiliza **em vez do comando anterior**:

```bash
python3 priston.py universal work/backup/account.json \
  --character "$CHAR" --warehouse work/warehouse/warehouse.json \
  --observation 0 --out private/universal.json
```

Repetir `--character` para outras personagens da mesma conta confirmada (até seis). `--observation` seleciona explicitamente uma observação; isto não constitui prova binária da associação. Nunca fundir observações divergentes cegamente. O JSON preserva os dados da origem, incluindo itens não importáveis, atributos, skills e quests.

## 4. Instalar adaptador no Etervale

A partir da raiz deste Reader:

```bash
ETERVALE="$HOME/Transferências/Etervale-git" # ajustar
python3 integrations/etervale/install.py "$ETERVALE"
dotnet build "$ETERVALE/tools/PristonTale.DevAccounts" -c Release -m:1 -warnaserror
```

A atualização de v11 para a versão com limites de peso reconhece o hash do adaptador publicado, guarda `UniversalImport.cs.original` e recusa versões modificadas. Recompila sempre o DevAccounts após instalar/atualizar. O instalador acrescenta apenas o comando `import-universal` ao DevAccounts e copia `UniversalImport.cs`. Guarda `Program.cs.original`; é idempotente para a mesma versão e recusa source inesperada. Rever `git -C "$ETERVALE" diff` e não publicar a integração no Etervale sem revisão. O Reader não tem dependência de execução do Etervale para exportar.

## 5. Rever catálogo e preparar mapa

```bash
python3 integrations/etervale/catalog_review.py \
  --db "$ETERVALE/data/pristontale.db" \
  --backup private/universal.json --out private/catalogo-etervale.json
# Só se não tens já um mapa pessoal:
cp -n integrations/etervale/mapping.translations.json private/mapping.json
```

O catálogo é lido sem escrita. O mapa de traduções contém 14 correspondências anteriormente verificadas no catálogo de teste; revê a adequação a outra versão. `mapping.example.json` é um mapa vazio para começar sem aprovações. Um mapa pode conter códigos legados ou IDs individuais (`NomePersonagem:0`, `warehouse:3`), que têm prioridade. Campos: `key` (chave Etervale), `count`, `aging`, `specClass` (0 sem especialização, 1–11 conforme enum do Etervale). Exemplo:

```json
{"0x01042A00":{"key":"WM126"},"NomePersonagem:17":{"key":"OS108","specClass":0}}
```

A segunda entrada é apenas um exemplo de aprovação consciente de perda de especialização. Não aplica isso a todos os itens automaticamente. Para reproduzir a migração histórica de 136 registos, usar o mapa pessoal experimental já entregue, que aprovou 34 sheltoms sem a especialização original. Os registos restantes devem permanecer no backup; não substituir arbitrariamente por itens semelhantes.

## 6. Planear a migração (sem criar conta)

```bash
ETERVALE="$HOME/Transferências/Etervale-git"
ACCOUNT='migration_test'
python3 integrations/etervale/stage.py plan \
  --repo "$ETERVALE" --db "$ETERVALE/data/pristontale.db" \
  --stage "$ETERVALE/data/migration-plan.db" \
  --backup private/universal.json --account "$ACCOUNT" \
  --mapping private/mapping.json
```

O plano cria uma cópia SQLite consistente (inclui WAL), valida catálogo, recria itens em memória e lista `ready`/`unresolved`. Para aceitar contagens brutas de itens acumuláveis e aging candidato, acrescentar `--accept-raw-counts --accept-aging-candidates` **ao plan e ao apply**, após revisão. O relatório inclui `CarriedWeight`, `MaxWeight`, HP/MP/stamina e limites de armazenamento, bem como `Destination` de cada registo aceite. Por padrão, não importa registos que excedam o peso ou espaço das mochilas. Com `--overflow-to-warehouse` (usar no plan e apply), tenta transferir registos completos para o armazém, depois de reservar espaço para o armazém original. Se não couber, o registo fica bloqueado e permanece no backup; não se distribuem atributos automaticamente. Não há garantia de preservar todos os itens em caso de limites insuficientes. Cada repetição exige um caminho de staging novo (ex. `migration-plan-v2.db`). O original nunca é modificado pelo wrapper. Não promover uma base de teste para produção.

## 7. Criar a conta e a personagem

Se aprovas os itens e a recriação aproximada dos stats, usa:

```bash
python3 integrations/etervale/stage.py apply \
  --repo "$ETERVALE" --db "$ETERVALE/data/pristontale.db" \
  --stage "$ETERVALE/data/migration-playable.db" \
  --backup private/universal.json --account "$ACCOUNT" \
  --mapping private/mapping.json --accept-recreated-stats
```

Por padrão o apply recusa registos bloqueados. Se reveste o plano e aceitas expressamente omissões, acrescenta `--allow-partial`; as contagens/aging candidatos exigem também as flags do plan, se usadas. Cria **nova** senha pedida sem eco; usa 8–20 letras ASCII/números ou `._-` (limite real do cliente: 20). O ID também deve ser compatível e ter até 20 caracteres. A senha antiga nunca é necessária. A ferramenta usa `PasswordHasher` e repositórios nativos, conta normal sem GM, nível restaurado pelo XP nativo, tier desbloqueada pelo nível, pontos de atributos e skills livres, gold conhecido. Os itens são cópias perfeitas do catálogo, aging por regras nativas; rolls/mixing/quests/skills aprendidas e atributos originais não são reproduzidos fielmente. O gold desconhecido do armazém fica zero apenas com aceitação parcial. Não há merge de contas ou nomes existentes. Uma falha pode deixar a cópia parcialmente escrita: não reutilizar, criar nova cópia.

A mensagem `Imported into staging database only; account has normal player permissions.` indica que a gravação terminou.

## 8. Entrar no Etervale com a conta migrada

Encerra o servidor habitual com Ctrl+C, se estiver em execução. Abre dois terminais na raiz do Reader. Cada terminal deve definir `ETERVALE` novamente; variáveis shell não passam automaticamente entre terminais.

Servidor de teste:

```bash
ETERVALE="$HOME/Transferências/Etervale-git"
bash scripts/run-server.sh "$ETERVALE" "$ETERVALE/data/migration-playable.db"
```

Usa o nome real do DB criado (por exemplo `migration-playable-v2.db` na migração anterior). O script compila e inicia com `--Database:Provider=Sqlite` e caminho absoluto da cópia. Não usar o `scripts/run-server.sh` **do Etervale** por engano: inicia o DB original. Espera `Etervale TLS listening on port 10009`.

Cliente local, noutro terminal:

```bash
ETERVALE="$HOME/Transferências/Etervale-git"
bash scripts/run-client.sh "$ETERVALE"
```

O script cria configuração separada em `data/client-migration.json` no Etervale (`tcp://localhost:10009`). Entra com o ID de conta exato (`migration_test`, 14 caracteres) e a nova senha; o nome da personagem **não** é o ID. Não repetir tentativas em série.

### Diagnóstico de login

```bash
python3 integrations/etervale/account.py check \
  --db "$ETERVALE/data/migration-playable.db" --account migration_test
sudo lsof -nP -iTCP:10009 -sTCP:LISTEN
sudo lsof -nP "$ETERVALE/data/migration-playable.db"
```

Confirma conta, senha, compatibilidade com cliente, personagem e mesmo PID entre porta e DB. `login throttled` indica limitação temporária (5 falhas por conta / 300s nos defaults consultados); aguarda a janela, não desativa proteções. Se a senha não for válida e se trata da tua conta local de staging, parar servidor/cliente e usar `account.py reset --db ... --source-db "$ETERVALE/data/pristontale.db" --account migration_test`. Não modifica personagens. A senha nunca é impressa. Para diagnosticar transmissão, `python3 integrations/etervale/login_debug.py install "$ETERVALE"` e recompilar com o lançador; regista apenas comprimentos e booleanos. `... login_debug.py restore "$ETERVALE"` repõe o original se não houve outras alterações; recompilar. A versão antiga do diagnóstico tinha uma comparação hardcoded; se ainda existir esse backup, restaurar manualmente após revisão.

## 9. Validar em jogo

Conferir nível, tier, pontos livres, gold, mochila principal/secundária, armazém, aging e especializações. Alocar atributos/skills e equipar manualmente. Sair e voltar a entrar para confirmar persistência. Se a personagem só anda, comparar peso atual/máximo e stamina: o Etervale força caminhada quando sobrecarregada. O importador v11 validava espaço, mas não garantia peso abaixo do limite quando os pontos ficavam livres. A versão com limites de peso recusa sobrecarga e inicializa vitais completos; testar primeiro num novo staging. Não corrige bases já migradas automaticamente. Guardar itens no armazém ou alocar os atributos desejados; não alterar regras de movimento. A causa deste caso ainda não foi comprovada. Nenhuma migração integral está garantida.

## 10. Desenvolvimento

- `priston.py`, `src/`: CLI, reassemblagem TCP offline, perfis binários, inventário, exportação, armazém, validação e formato universal.
- `integrations/etervale/`: adaptador C#, instalador, staging, mapa genérico, catálogo e ferramentas de conta/diagnóstico.
- `scripts/`: lançadores locais isolados. `tests/`: testes de unidade e regressão histórica. `docs/`: formatos e referências.

`python3 -m unittest discover -s tests -v` funciona num clone limpo; testes dependentes de evidência real fazem skip explícito. Para reproduzir a regressão histórica, copiar **localmente** do pacote v11 as pastas `results/`, `evidence/`, `validation-v5/`, `validation-v6/`, `validation-v7/`, `validation-v10/` (ignoradas pelo Git). Os outros scripts históricos continuam disponíveis; `priston.py historico --help` requer os ficheiros privados e o IPv4 explícito. Os docs históricos completos e relatórios continuam no ZIP v11, não devem ser publicados sem revisão.

[Roadmap e critérios de aceitação](docs/ROADMAP.md). Próximos passos: compilar e validar peso/vitais no Etervale real, completar mapeamentos, melhorar recuperação das especializações, conservar informação de variantes, automatizar validação de persistência e testar outras contas. Não alterar o motor do Etervale para facilitar a migração sem justificar. Testar sempre numa cópia nova.

Referências: [perfis binários](docs/FORMATOS.md), [source Summit](docs/REFERENCIAS.md), [adaptador](docs/ADAPTADOR.md). Não assumir que o protocolo Summit é idêntico ao Reloaded. Não há licença de redistribuição definida para este repositório; manter privado até decisão do proprietário.


## 11. Revisão de recuperação (depois do patch de peso)

Este passo complementa, não substitui, o `plan` nativo. Não aprova automaticamente nomes parecidos nem extrapola máscaras de classe. Guarda todos os outputs em `private/`.

### Catálogo e especialização

```bash
ETERVALE="$HOME/Transferências/Etervale-git"
python3 integrations/etervale/review_pending.py \
  --db "$ETERVALE/data/pristontale.db" --backup private/universal.json \
  --mapping private/mapping.json --out private/recovery-review.json
```

O relatório lista cada registo, candidatos por código/nome, nível observado, overrides existentes (incluindo `specClass:0`), máscaras confirmadas visualmente e conflitos. Um alias é **hipótese**, não prova de equivalência. A opção `--spec-evidence private/spec-evidence.json` permite fornecer uma lista de observações manuais, cada uma com `id`, `code`, `mask`, `label` e `reference` (tooltip/captura). O ID, código e máscara devem corresponder ao backup; referências são fornecidas pelo operador, não validadas automaticamente por visão. Uma classe vista num item não autoriza conversão automática de todos os itens com a mesma máscara. Se o relatório mostra um conflito, não aplicar a hipótese global.

Depois de rever o catálogo e as evidências, cria `private/approvals.json` com decisões individuais, por exemplo (valores **fictícios**):

```json
[{"id":"Hero:0","source_code":"0x01042B00","mask":4,"reason":"tooltip e catálogo revistos","mapping":{"key":"WM127","specClass":7}}]
```

```bash
python3 integrations/etervale/review_pending.py \
  --db "$ETERVALE/data/pristontale.db" --backup private/universal.json \
  --mapping private/mapping.json --approvals private/approvals.json \
  --out private/mapping-reviewed.json
```

Preserva os overrides anteriores não alterados, recusa código/máscara divergentes, IDs repetidos, registos parciais/espelhos e chaves ausentes do catálogo regular. O `plan` nativo ainda é obrigatório. Não inventar equivalência de variante/premium/quest, contagem, aging ou spec para obter 100%.

### Armazém e distribuidor: cobertura e evidência

```bash
python3 src/coverage.py private/warehouse.pcapng private/distributor.pcapng \
  --client "$CLIENT_IP" --out private/coverage.json
```

Relata fragmentos reconhecidos, erros de framing e metadados do pacote seguinte, sem exportar payloads opacos nem fundir sessões. O parser de armazém também conserva os campos inteiramente presentes num prefixo parcial, em `partial_stats_candidate`, sem completar com zeros; o item continua parcial e não importável. Reexporta para uma pasta nova com `priston.py armazem` para obter os campos adicionais.

Para novas páginas visuais, cria `private/pages.json` com a estrutura abaixo, usando fotos da **mesma observação** e nomes/quantidades transcritos fielmente. Substitui os valores de exemplo e calcula cada hash com `sha256sum private/photo.jpg`.

```json
{
  "schema":"priston.visual-pages/1", "kind":"distributor", "snapshot":"sessao-01",
  "character":"Hero", "total":2, "capacity":800,
  "pages":[{"photo":"photo.jpg","sha256":"HASH_REAL","start_index":0,
    "displayed_total":2,"capacity":800,"items":[{"name":"Item A","quantity":1}]}]
}
```

Para armazém, `kind` é `warehouse`; `total` e `capacity` devem ser conhecidos nessa observação. `start_index` é zero-based e não pode ser inferido do nome do item. Páginas sobrepostas têm de concordar; duplicados em posições diferentes são conservados. Não inventar contador ou ordem se não estiverem visíveis. Pode incluir `expires_in_days_at_capture` quando observado.

```bash
python3 src/observations.py --backup private/universal.json \
  --manifest private/pages.json --out private/universal-with-pages.json
```

As observações visuais ficam separadas do snapshot binário. Uma lista visual completa **não** torna os records binários completos, não prova gold e não é importada automaticamente. O distribuidor não tem ainda perfil binário reconhecido e o adaptador não recria prémios pendentes: conserva-os como evidência.

### Validação nativa do peso e auditoria depois da migração

Usa o patch de peso já compilado e uma cópia de staging nova, mantendo o servidor de teste encerrado durante o apply/audit. Executa `plan` com o mapa revisto (ou o experimental anterior), `--overflow-to-warehouse` e as flags aceites; compara peso e capacidade. Revê `blocked` e `Destination`. Não aceitar omissões sem analisar. Exemplo de apply **parcial**, só após essa revisão:

```bash
set -o pipefail
python3 integrations/etervale/stage.py apply \
  --repo "$ETERVALE" --db "$ETERVALE/data/pristontale.db" \
  --stage "$ETERVALE/data/migration-playable-v3.db" \
  --backup private/universal.json --account migration_test \
  --mapping private/mapping.json --overflow-to-warehouse \
  --accept-recreated-stats --accept-aging-candidates --accept-raw-counts \
  --allow-partial | tee private/apply-v3.log
python3 integrations/etervale/verify_import.py \
  --db "$ETERVALE/data/migration-playable-v3.db" --account migration_test \
  --apply-log private/apply-v3.log --out private/audit-v3.json
```

Auditoria só de leitura: verifica conta normal não bloqueada, personagens, nível/tier, pontos, dinheiro, vitais, limites reportados pelo motor, quantidade/código/aging agregados por destino, instâncias únicas e totais do armazém. Não verifica rolls/spec exatas nem recalcula stats no motor Python. Requer relatório de **apply concluído**, antes de jogar; após ações em jogo os valores podem mudar legitimamente. Depois inicia servidor/cliente conforme secção 8, testa corrida e relogin. Se houver `FAIL`, não promover a base.

## Revisão de stacks do distribuidor e fingerprints de especialização

O manifesto visual `priston.visual-pages/2` (apenas distribuidor) distingue `displayed_total`/`capacity` do contador da interface, `observed_stacks`, `observed_units` e `expected_stacks` (contagem de linhas confirmada pelo operador). As páginas usam índices absolutos, zero-based; sobreposições iguais são unidas, não somadas. Um nome repetido noutro índice não é fundido automaticamente. Um contador cortado numa foto fica `null`; pelo menos uma foto deve fornecer o contador completo. `operator_confirmed_end` só declara cobertura visual completa quando todos os índices esperados estão presentes; não prova a leitura binária. `missing_entries` é `null` quando não se conhece a contagem de linhas. A validade observada é relativa à data da captura, não uma nova duração no destino. Não resgatar nem criar prémios automaticamente.

O manifesto `priston.tooltip-fingerprints/1` contém observações manuais com SHA-256, origem (`owner`, personagem ou `warehouse`), nome, classe visível (`label`) e pelo menos três campos do tooltip. Valores inteiros/listas são comparados exatamente; `{ "truncated_tenth": 2.1 }` corresponde a um campo positivo mostrado truncado a uma casa decimal. Apenas um único registo completo, não espelho, com máscara não nula pode produzir uma evidência por registo. Ambiguidades e divergências não alteram o backup. Não se infere uma classe para todos os itens com a mesma máscara.

Os ficheiros privados de revisão podem ser guardados em `private/visual-review/` (extrair a pasta de evidências privada aí). Partir de `private/universal.json` e `private/mapping.json` como no processo anterior. Na raiz do Reader:

```bash
ETERVALE="$HOME/Transferências/Etervale-git"
python3 src/observations.py --backup private/universal.json \
  --manifest private/visual-review/distributor-manifest.json \
  --out private/universal-reviewed.json
python3 src/tooltip_evidence.py --backup private/universal-reviewed.json \
  --manifest private/visual-review/tooltip-manifest.json \
  --out private/spec-evidence.json
python3 integrations/etervale/review_pending.py \
  --db "$ETERVALE/data/pristontale.db" --backup private/universal-reviewed.json \
  --mapping private/mapping.json --spec-evidence private/spec-evidence.json \
  --out private/recovery-review-v2.json
```

`distributor_records` no relatório contém sugestões pelo nome do catálogo (ou tradução candidata), não mapeamentos aprovados. Não importar prémios como inventário, gold ou premium. Para aceitar as propostas de especialização diretamente observadas, rever o ficheiro `approvals-direct.json`, verificar que cada ID aparece em `spec-evidence.json` com classe/código/máscara concordantes e que o catálogo destino continua adequado. Depois, se aceites:

```bash
python3 integrations/etervale/review_pending.py \
  --db "$ETERVALE/data/pristontale.db" --backup private/universal-reviewed.json \
  --mapping private/mapping.json --approvals private/visual-review/approvals-direct.json \
  --out private/mapping-reviewed.json
```

`approvals-optional-name-candidates.json` é uma lista separada de equivalências candidatas, não uma aprovação automática. Revê identidade, stats e função; se aprovares, usa o comando acima com o novo ficheiro de propostas e `--mapping private/mapping-reviewed.json`, escrevendo outro nome de saída. Faz `plan` numa nova cópia de staging com `private/universal-reviewed.json` e o mapa resultante. Mantém o `--overflow-to-warehouse` opcional, e aceita apenas as perdas/quantidades que reveste. Não há mudança C# neste patch. A versão anterior continua a não importar observações de distribuidor: são dados de preservação até existir suporte nativo validado. Nunca promover os manifests, fotografias ou mapeamentos privados para Git.

## 12. Aplicar especializações observadas e auditar a gravação

A partir de um relatório `recovery-review-v2.json` já gerado com as evidências dos tooltips, prepara uma lista de propostas por instância. Por padrão, só propõe alterações de especialização com observação direta e identidade já mapeada ou coincidente por código/nome. Não altera a base, não aprova aliases, não substitui overrides não nulos e não replica máscaras desconhecidas. `--include-mask-candidates` é uma opção experimental: propõe adicionalmente recuperar classes de registos anteriormente recriados com `specClass:0`, inferidas de outra instância com a mesma máscara. Não é uma confirmação visual individual. Revê o JSON antes de aplicar; cada entrada contém `previous_mapping` para recusar alterações se o mapa de base entretanto mudou.

```bash
ETERVALE="$HOME/Transferências/Etervale-git"
python3 integrations/etervale/prepare_approvals.py \
  --review private/recovery-review-v2.json --out private/approvals-direct.json
# Depois de rever as propostas:
python3 integrations/etervale/review_pending.py \
  --db "$ETERVALE/data/pristontale.db" --backup private/universal-reviewed.json \
  --mapping private/mapping.json --approvals private/approvals-direct.json \
  --out private/mapping-direct.json
python3 integrations/etervale/install.py "$ETERVALE"
dotnet build "$ETERVALE/tools/PristonTale.DevAccounts" -c Release -m:1 -warnaserror
set -o pipefail
python3 integrations/etervale/stage.py plan \
  --repo "$ETERVALE" --db "$ETERVALE/data/pristontale.db" \
  --stage "$ETERVALE/data/migration-plan-spec.db" \
  --backup private/universal-reviewed.json --account migration_test \
  --mapping private/mapping-direct.json --overflow-to-warehouse \
  --accept-raw-counts --accept-aging-candidates | tee private/plan-spec.log
```

A versão 2 do relatório nativo apresenta `RequestedSpecClass` e `JobSpecMask` (máscara do destino efetivamente criada; não é a máscara legada). O motor pode impor uma classe fixa do template mesmo quando se solicita classe 0. Uma especialização não nula pedida mas diferente da criada é bloqueada. `verify_import.py` compara agora código, quantidade, aging e máscara nativa por destino para relatórios v2. Relatórios anteriores continuam auditáveis, mas indicam `specialization_checked: false`. Esta comparação não prova fidelidade dos rolls, nem substitui verificação em jogo. O instalador conserva backups de versões anteriores com nomes por hash se necessário e recusa alterações locais desconhecidas. Usar uma cópia nova para o apply e os mesmos flags do plan; se existirem bloqueios, só usar `--allow-partial` após revisão explícita.

O distribuidor permanece separado dos itens possuídos. `distributor_records` contém apenas sugestões por nome/alias; nenhuma aprovação de inventário se aplica a recompensas. Uma entrega fiel depende de suporte nativo a prémios pendentes, verificação do efeito e prazo original e semântica do contador. Não converter automaticamente em itens da mochila, reiniciar prazos ou usar starter gifts/GM como substituto. Se não há equivalente, conservar o stack no backup.
