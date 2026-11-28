# V11 — formato universal e adaptador Etervale (pré-integração)

## Resultado confirmado

- Exportação `priston.universal/1` sem credenciais, preservando dados originais, proveniência, incertezas, posições, quantidades brutas, atributos, especializações, skills, quests, aging, mixing e registos parciais.
- 103 registos de personagem A e 14 de personagem B em ficheiros separados (não presumimos a conta comum). A seleção explícita `--warehouse ... --observation 0` associa a observação por decisão do operador, não por prova da captura. Preserva 50 registos completos e 1 parcial; gold desconhecido.
- Conversão candidata de código legado para chave de catálogo baseada nos `sin*` do Summit, incluindo numeração não linear depois de 25. Famílias ambíguas ficam sem chave. Etervale usa um algoritmo diferente (`ItemCodes`); nunca copiamos diretamente o DWORD legado para o save.
- 72 testes Python passaram (8 novos). A cópia SQLite usa o mecanismo oficial de backup, incluindo WAL.

## Referências exatas consultadas

- [DevAccounts/Program.cs](https://github.com/GabrielAsafe/Etervale/blob/main/tools/PristonTale.DevAccounts/Program.cs): criação por IAccountRepository + PasswordHasher, ICharacterRepository, CharacterRecordFactory; switch de comandos.
- [GM tier](https://github.com/GabrielAsafe/Etervale/blob/main/docs/GM_TIER_TESTING.md): sem argumento mantém nível; tier explícita pode aumentar nível; aprende skills rank 1. Não reutilizamos o comando diretamente porque se pretende deixar pontos livres.
- [GM items](https://github.com/GabrielAsafe/Etervale/blob/main/docs/chat-and-gm.md): `/@put_perf` usa cópias perfeitas e aging; `ItemRoller.CreatePerfect` também é utilizado por `StarterGifts.Create`.
- [PlayerCharacter](https://github.com/GabrielAsafe/Etervale/blob/main/Shared/PristonTale.Simulation/Characters/PlayerCharacter.cs): `RestoreProgress`, `AwardExperience`, `LevelUp` e pontos.
- [AgingRules](https://github.com/GabrielAsafe/Etervale/blob/main/Shared/PristonTale.Simulation/Items/Aging/AgingRules.cs): Ageable, MaxLevel e LevelUp.
- [CharacterStateCodec](https://github.com/GabrielAsafe/Etervale/blob/main/Persistence/PristonTale.Persistence.Abstractions/Characters/CharacterStateCodec.cs) e [WarehouseStateCodec](https://github.com/GabrielAsafe/Etervale/blob/main/Persistence/PristonTale.Persistence.Abstractions/Warehouses/WarehouseStateCodec.cs): codecs nativos, identidade única, layout e restore.
- [WorldDataFactory](https://github.com/GabrielAsafe/Etervale/blob/main/Persistence/PristonTale.Persistence.Abstractions/WorldData/WorldDataFactory.cs), [IWorldDataRepository](https://github.com/GabrielAsafe/Etervale/blob/main/Persistence/PristonTale.Persistence.Abstractions/WorldData/IWorldDataRepository.cs): catálogo efetivo na base local, não no Git.
- [ItemCodes](https://github.com/GabrielAsafe/Etervale/blob/main/Shared/PristonTale.Simulation/Items/ItemCodes.cs), [Summit header](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/inventory/legacy/sinItem_legacy_client.h#L65-L250).

## Execução

Consultar o README na raiz. Os resultados posteriores de integração substituem o estado pré-integração desta nota.

## Política de progressão

Cria a classe no nível 1, desbloqueia tier pelo nível de destino (limiares 20, 40, 60, 80), ganha XP até ao início do nível capturado pelo `AwardExperience`, o que atribui pontos pelos métodos nativos. Não chama `/unlocktier 5` (elevaria ao máximo), não aloca atributos nem aprende skills, não dá recompensas de quests. O backup conserva dados originais para eventual reconciliação futura. Itens recriados ficam nos inventários ou armazém; o jogador aloca os pontos e equipa manualmente. Starter gifts marcados como recebidos para evitar itens extra. Espelho de arma suspeito e registo incompleto não são duplicados nem descartados silenciosamente: ficam bloqueados no relatório.

## Limites / testes pendentes

O ambiente desta entrega não dispõe do SDK .NET, assets ou DB real Etervale. O C# foi escrito com base nas interfaces e métodos consultados no repositório, mas não foi compilado nem executado. Não há números reais de correspondências de catálogo, nem prova de login jogável. A integração foi preparada como extensão local do DevAccounts; GitHub disponível em leitura, sem commit. Falta compilação, teste do plan e apply no catálogo local, verificar roundtrip real, peso, slots/belt/questbox, compatibilidade e ajuste de chaves. Limite de espaço pode impedir itens: não cria itens automaticamente fora dos limites. O formato universal está implementado e testado em Python. O importador C# é pré-integração, não uma migração completa validada.
