# Referências de trabalho

Links da source Summit consultados ao longo da conversa, branch `main` (pode evoluir). Estes links não provam a implementação interna do Reloaded; foram utilizados como referência para hipóteses e comparação dos dados próprios.

- [record.h — estruturas de persistência](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/SrcGame/src/systems/persistence/character_record/record.h) — blob anteriormente indicado: 70398297416125d748681ec4f0ca332fe41eaa4d.
- [record_legacy_client.inl — receção dos records](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/persistence/character_record/record_legacy_client.inl#L2737-L2763) — blob anteriormente indicado: 88ed58248eefb4bd73dba23b1833740ef3161a3b.
- [record_legacy_server.inl — escrita persistente](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/persistence/character_record/record_legacy_server.inl#L3387-L3468).
- [smPacket.h — smCHAR_INFO](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/smPacket.h#L705-L826) — blob anteriormente indicado: 1be269a8e265f45c67db4274cc17b3a9b6e109b1.
- [Compressão legada](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/gameplay/legacy_support/PlaySubCompressionLegacyCommon.inl).
- [Interpretação de XP](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/gameplay/legacy_support/PlaySubExpValueLegacyCommon.inl).
- [Constantes das quests](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/gameplay/quests/legacy/SinQuestLegacyShared.h).
- [Configuração ptReg.rgx](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/platform/windows/registry/smReg_legacy_client.inl).
- [PostBox: estruturas](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/smPacket.h#L957-L1000), [persistência](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Shared/persistence/character_record/record_legacy_server.inl#L6662-L6786), [cliente](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/SrcGame/src/systems/network/client/netplay.cpp#L5680-L5756).
- [Catálogo de códigos de itens](https://github.com/GabrielAsafe/priston_summit/blob/main/SourceCode/Content/canonical/item_profiles/client_item_code_map.json).
- [Wiki do Priston — quest de nível 110](https://wiki.priston.com.br/index.php/Quest_do_Level_110). A associação entre esta quest e o código 256 continua experimental.

Os blobs acima foram registados nas versões anteriores; não foram novamente obtidos nesta sessão de empacotamento. Quando precisar de estudar um formato, consulte a source exata e registe commit/linha, não assuma a equivalência com o cliente oficial.
