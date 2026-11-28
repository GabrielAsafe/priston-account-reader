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
