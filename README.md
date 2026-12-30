# Blue Lock Bot

Bot de Discord em modo **carreira solo**, inspirado em Blue Lock.

> Sem cartas: você é **um atacante só**. Treina, evolui, escolhe a arma (pé),
> libera o **EGO** e joga **partidas 11x11 ao vivo** como camisa 9.

## Comandos

| Comando | O que faz |
|---|---|
| `/comecar` | cria seu jogador (uma vez) |
| `/tutorial` | passo a passo de como jogar, sem entregar habilidades escondidas |
| `/perfil` | vê nível (1–20), atributos, arma, Flow e ego — sem habilidades escondidas |
| `/perfil` | vê nome, posição, atributos, arma, ego e gols |
| `/treinar` | treina 1 atributo (Chute, Velocidade, Drible, Passe, Finalização, Instinto) |
| `/arma` | escolhe seu estilo — tipo de finalização/jogo com bônus em %: de primeira (+15% chute), colocada (+25% precisão), potência (+30% chute), vôlei, cabeça, driblador (+30% drible), velocista (+30% velocidade), passador (+30% passe), defensivo (adversário marca menos), completo (+10% em tudo) |
| `/arma-propria` | cria sua ARMA (**sem % nenhum** — só nome/recebe/bate pra narração): `/arma-propria nome:X recebe:Y bate:Z`. % é só do estilo (`/arma`) |
| `/ego` | libera o modo EGO (nível 3+) — ativa sozinho nas partidas |
| `/jogar` | joga uma partida 11x11 ao vivo (você é o nº9) |
| `/carreira` | mapa da carreira nas fases do mangá: Pique-Pega → Primeira Seleção → 100 Gols → Time de 3 → Seleção Final/U-20 → Liga Neo Egoísta → Copa do Mundo U-20 (não acaba) |
| `/piquepega` | Oni Pretend: fuja do pegador 3x (não termine como pegador!) |
| `/time3` | escolha 2 parceiros do Time de 3 (cada um dá +15% num atributo) |
| `/clube` | escolha seu clube europeu U-20 na Liga Neo Egoísta (Bastard/Barcha/Manshine/Ubers/PXG) |
| `/wildcard` | segunda chance secreta de eliminado — só 1 sobrevive |
| `/sideb` | **Side-B do Buratsuta (só na Copa!)** — Bird Cage (136s, 3 duplas passam) → **Taboo Game** (sua estatística mais forte é tirada — igual ao Nagi proibido de dominar) → Buratsuta 3, um dos 26 do Japão |
| `/assistir` | **partidas REAIS de outros jogadores**: quem clicou em `/jogar` publica os lances num feed — você assiste **ao vivo, lance a lance** (ou revê a **última partida real** dele) com nota de 6,0 a 10,0 e melhor da partida. Nunca inventa partida. |
| `/posicao pedra|papel|tesoura` | **pedra-papel-tesoura** pra formar o time (igual ao Time Z): ganhou, escolhe a posição; perdeu, o time define |
| `/observar` | antes da partida, olha quem tá em campo e decide com cada um: **passar pra ele / ignorar / rivalizar** — a próxima `/jogar` realiza a decisão (tabela mais fácil com ele, sem lance se ignorado, duelo direto se rivalizado) |
| `/quimica @Jogador` | química com outro jogador (0–100): tabela/assistência sobem; 80+ é **reação química** 🔥⚗️ |
| `/ranking` | ranking do Blue Lock **pelo número** (menor = melhor; o número é o ranking, embaralhado 1–300) |
| `/reset` | apaga seu jogador e recomeça |

## Como a partida funciona

- A partida simula lances minuto a minuto (5' a 90').
- Quando a bola chega em você, seu chute tem chance de gol calculada por
  **Finalização + Instinto + arma** — e **+EGO** se o modo estiver liberado.
- O resto do seu time também marca; o adversário marca conforme sua média.
- Gols e vitória dão XP. Subir de nível sobe todos os atributos.
- **Flow** 🌊 — boas ações seguidas sobem sua fluidez; em Flow, seus chutes ganham bônus.
- **Nível 6 libera o EGO** 🔥 — bônus de gol e chance de gol salvador nos acréscimos.
- **Narração pela sua arma** 🎙️ — cada lance usa o nome, o *recebe* e o *bate* da arma que você criou (ou do estilo que escolheu).
- **Copa sem fim** 🏆 — como o mangá ainda avança, Bird Cage/Taboo não são o fim: na Copa (fase 6) você treina (`/treinar`) e joga (`/jogar`) pra subir de nível (30 pontos por nível; adversários ficam mais fortes). `/assistir` mostra as partidas dos outros times enquanto a sua não rola.
- **Observação pré-partida** 👀 — no início da partida o jogador olha quem tá em campo e decide pra cada um: passar / ignorar / rivalizar. A `/jogar` realiza a decisão na narração.
- **Química entre jogadores** ⚗️ — ideia do Brian (não tem no mangá, mas liga os jogadores de forma lógica): tabela e assistência com companheiro sobem; química alta (80+) vira **reação química** na narração e aparece no `/perfil` e no resultado da partida.
- **Número, quarto e Anri** 🔢 — seu número é o **ranking embaralhado entre 1 e 300** (mangá: Isagi era 299; não é 399 nem camisa fixa), sobe com gols/vitórias; seu **quarto é sorteado** (você não escolhe time); treinar/jogar muito faz a **Anri Teieri te chamar** pro treino especial e o Ego reclassifica você pra cima. Posição se decide no **pedra-papel-tesoura** (igual ao Time Z).
- **Side-B do Buratsuta** 🐍 — igual ao mangá (caps. 311/327), ele **só acontece no fim**: durante a fase de grupos da Copa do Mundo U-20, o Buratsuta escolhe 2 vagas dos 26 do Japão (Sae já tem a terceira). 301 jogadores disputam: **Bird Cage** (roubar a bola da jaula em 136s, só 3 duplas passam) → **Taboo Game** (torneio de 6 em que sua melhor estatística é tirada/ignorada no cálculo — se Instinto é seu forte, você não pode dominar a bola, igual ao Nagi). Vencer = **Buratsuta 3** nos 26 — o Ego jura que não escala você. Sem proposta no meio da carreira, sem limbo.
- **Habilidades escondidas** ✨ — Metavision, Olho de Predador e outras **não aparecem em menu nenhum**. O bot observa o que você FAZ (passes, rebotes, voleios, Flows...) e libera sozinho na evolução, quando seu estilo despertar.

## Rodar

Precisa de um token de bot do Discord.

```bash
pip install -r requirements.txt
DISCORD_TOKEN=seu_token python bot.py
```

- `PORT` (opcional): sobe o painel HTTP em `/` e `/painel`.
- Token vai **só** na variável de ambiente — nunca no código.

## Save

Por enquanto o progresso fica **em memória**: vale enquanto o processo está
no ar e **se perde ao reiniciar**. O save permanente é o próximo passo
(serviço separado, igual ao bot do Tokyo Ghoul).
