# Perfis binários e critérios de validação

Todos os offsets nesta nota são relativos ao início do record, salvo indicação em contrário. Little endian. As estruturas não são uma especificação oficial do Reloaded; são perfis de leitura experimental, reproduzidos a partir de dados fornecidos. Não utilizar para gerar mensagens para o servidor oficial.

## PS_TAILID 1.10 (Summit)

400 bytes: cabeçalho fixo de 16 bytes, conta de 32 bytes no offset 16, 11 nomes de 32 bytes a partir de 48, texto terminado em NUL. Validado na conta de teste `teste` -> `personagem de teste`. O leitor exige o tamanho exato e não pesquisa automaticamente diretórios de contas.

## RC 1.50 (Summit, DAT persistente)

O teste de 2025 devolveu: 16 384 B físicos; tamanho declarado 1964; segundo inteiro 4 (`0x00000004`); assinatura `RC 1.50\0` no offset 8. Na v2 o segundo inteiro era tratado como opcode de rede, o que rejeitou indevidamente este DAT. O record de teste demonstrou metadados no offset 1780: `(0,2,2,168)`, e dados de itens a partir de 1796. Dois blocos de 83 e 85 bytes terminam exatamente em 1964; ambos descomprimem para 556 bytes. Coordenadas/posições `(0,155,502,0)` e `(1,23,436,0)`. Perfil v2 antigo esperava metadados em 1788/dados em 1804; não usar este layout cegamente. A diferença de 8 bytes não está explicada ao nível de cada campo.

`personagem de teste`: classe 1, nível 1, atributos 28/6/21/17/27, gold 0, XP 0, pontos 0. Save offset candidato 480, field 3, posição -105863/-4381919, skills a zero e histórico 0. Os candidatos 472/476 produziram valores suspeitos; não confundir plausibilidade com confirmação. O novo parser usa o perfil 1780 para segundo inteiro 4, sem descodificar as quests antigas. O ficheiro real não foi anexado a esta conversa; teste real deste perfil reconstruído ainda pendente no Fedora.

## RC 3.00 (Reloaded, captura offline)

Record declarado 16 384 B; fragmentos observados totalizam 16 320 B (faltam 64 B). Nas capturas disponíveis, os dados de inventário terminam em 16088 para personagem A e 7200 para personagem B, antes da cauda ausente. O leitor exige nome explícito da personagem e filtra apenas dados recebidos. Não exporta buffers brutos de autenticação ou campos de sessão.

| Offset | Campo | Tipo/confiança |
|---:|---|---|
| 0 | tamanho declarado | u32 |
| 8 | assinatura RC 3.00 | 8 B |
| 16 | nome | 32 B |
| 196 | classe | u32 |
| 200 | nível | i32 |
| 204–220 | força, espírito, talento, agilidade, saúde | 5 i32 |
| 308,312,316 | pares vida, mana, stamina | 2 i16 cada, candidatos |
| 332,404 | XP baixo e alto | candidatos |
| 340 | gold | i32 |
| 352 | pontos livres | i32 candidato |
| 388 | mudança de classe | u32 candidato |
| 508 | 20 níveis skills | 20 u8, validados para personagem A |
| 528 | 20 mastery | 20 u16 candidatos |
| 648 | máscara quests | u32 candidata |
| 760 | códigos de quest ativa | 2 u16 candidatos |
| 764 | palavras de estado quest | 7 u32 candidatos |
| 792 | histórico de quests | 32 u16 candidatos |
| 856 | contador histórico | i32 candidato |
| 5860 | quatro inteiros metadados inventário | throw/count/sub/bytes |
| 5876 | início dos blocos comprimidos | variável |

### Compressão dos itens

Cada bloco tem prefixo de tamanho u32 que inclui os quatro bytes do próprio prefixo. Na sequência comprimida, o byte de controlo tem comprimento nos 7 bits baixos; bit alto ligado significa preencher zeros, desligado significa copiar essa quantidade de bytes literais. Rejeitar comprimento zero, literal truncado, expansão excessiva e inconsistências de limite. Os 117 blocos observados de RC 3.00 produzem 548 bytes cada. A estrutura de 556 B do Summit antigo não é intercambiável.

Nos blocos descomprimidos RC 3.00, offsets 0/4/8/12 são índice, X, Y e posição candidatos; 40 código de item u32; 44–75 nome de item CP1252; 76/80/88 peso/preço/quantidade candidata. Não interpretar outros valores como stats, aging ou checksums sem comparação com a source e evidência visual. A fronteira dos grupos primário/secundário não prova que um item esteja equipado.

### Validações a conservar

- Roster: tamanho exato, cabeçalho, nomes.
- Record: assinatura, tamanho declarado, fronteiras, contagens plausíveis e nome esperado.
- Inventário: todos os blocos descomprimem exatamente para o tamanho do perfil; fronteira final igual à declarada na região.
- Quest: não mapear números ainda desconhecidos automaticamente.
- Dados incompletos: representar como desconhecidos, não preencher zeros artificiais.
- Captura: ordenar TCP, rejeitar lacunas/conflitos; não juntar fluxos distintos nem confundir segmento TCP com mensagem de aplicação. O leitor atual não é genérico para todas as variantes de fragmentação: reconhece a sequência observada de RC 3.00; não foi validado para outros protocolos/capturas.

## Adenda v5

As hipóteses de stats da v4 foram executadas nos PCAPs reais. A referência Summit é também compatível com a hipótese parcial de aging nos offsets 484/488/492/496 da Varinha Freyja. Não promover a interpretação a confirmada sem tooltip. Não interpretar a cauda >=500 de RC3.00. Ver IMPLEMENTACAO-V5.md para valores e regressão.
