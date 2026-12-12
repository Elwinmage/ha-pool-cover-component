<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../custom_components/pool_cover/brand/dark_logo.png">
    <img src="../../custom_components/pool_cover/brand/logo.png" alt="Pool Cover Detection" width="420">
  </picture>
</p>

# Pool Cover Detection
> <a href="https://elwinmage.github.io/elwintech/pt/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Faz parte do [**ElwinTech**](https://elwinmage.github.io/elwintech/pt/) — toda a casa no Home Assistant, com a sua vista 3D animada: edifício, água, aquário, manutenção e infraestrutura.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/commits/main)
[![tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/tests.yaml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/tests.yaml)
[![hassfest](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hassfest.yaml?branch=main&style=flat-square&label=hassfest)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hassfest.yaml)
[![HACS](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hacs.yaml?branch=main&style=flat-square&label=HACS)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hacs.yaml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Idiomas disponíveis:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Indicar ao Home Assistant se a cobertura da piscina está **estendida sobre a água** ou
**arrumada**, usando apenas uma captura de uma câmara que já
vigia a piscina.

Sem hardware adicional, sem sensor de contacto: a decisão é tomada com base na cor da
superfície da água.

> A interface da integração existe em inglês e em francês, a do cartão em inglês. Os nomes das entidades e dos botões são citados aqui em inglês, tal como aparecem.

<p align="center">
  <img src="../images/detection.webp" alt="Uma imagem inventada com a cobertura sobre metade da piscina, e a vista de deteção da integração" width="860">
</p>

*À esquerda: uma imagem inventada, com a cobertura estendida sobre metade da piscina. À direita: a* Detection view *da integração — cobertura a magenta, água a verde, píxeis rejeitados a laranja.*

## Como funciona

Cada píxel da superfície da piscina é classificado em relação a duas cores de referência
aprendidas durante a calibração — a água livre e a cobertura — expressas como
centroides no plano de cromaticidade normalizada:

```
r, g = R, G / (R + G + B)
```

Normalizar pela energia total torna a comparação insensível à exposição
global da câmara. É isso que permite que um único par de referências sirva
tanto de dia como para uma imagem noturna iluminada pelo projetor: na piscina de referência, centroides
aprendidos numa imagem *diurna* classificam uma imagem *noturna* sem qualquer falso
positivo.

Aprender as referências em vez de fixar uma fórmula no código é também o que torna
o detetor utilizável para além de uma só piscina. Medido na instalação de referência:

| par | distância no plano (r, g) |
|---|---|
| água ↔ cobertura de bolhas azul | 0,063 (dia), 0,057 (noite) |
| água ↔ branco puro | 0,121 (dia), 0,061 (noite) |

Uma cobertura de lâminas branca fica ao dobro da distância dessa água em relação à cobertura
azul, pelo que se separa pelo menos tão bem. Nada no código pressupõe uma
cor de cobertura em particular.

Um píxel a mais de `reject_distance` de *ambos* os centroides não pertence a nenhuma
das duas superfícies: folhas a flutuar, espuma, o reflexo de um céu luminoso. Esses são
excluídos da votação, e uma zona onde se acumulem demasiados é
declarada inutilizável em vez de ser decidida com o que resta. Os píxeis queimados
— o reflexo especular do projetor na água — ou não iluminados são
descartados antes disso.

### Só a água vota

Uma versão anterior cruzava a água com uma segunda zona colocada sobre o
enrolador, que transporta o sinal oposto. Foi abandonada: o enrolador
tem rodas. Uma zona que pode sair do enquadramento não é uma referência.

A banda morta da histerese é, por isso, a principal salvaguarda que resta. Permanecer
nela não é razão para continuar a responder para sempre com base numa medição antiga: após
algumas imagens indecidíveis seguidas, `tracker.py` devolve desconhecido em vez de
adivinhar.

Uma zona `cover_sample` pode ainda ser colocada sobre a cobertura arrumada, mas nunca
vota — apenas alimenta a calibração, e só enquanto não houver uma imagem da cobertura
estendida sobre a água.

### Calibrar com um clique

A integração foi pensada para ser calibrada a partir de um cartão Lovelace e não
de um ficheiro JSON, pelo que o motor já expõe aquilo de que um cartão assim precisa.

`learn_from_click(frame, point, config)` aprende uma referência a partir de um único
clique na cobertura, e o clique traz a sua própria etiqueta: cair dentro de uma
zona de água significa que a cobertura está estendida sobre a água, cair fora significa que
está arrumada. Neste segundo caso, as duas referências são aprendidas em conjunto — a
da água a partir da zona inteira, dezenas de milhares de píxeis, em vez de um
disco. Não há pergunta «que estado é este?» a responder, logo não há resposta errada.

Um clique não é uma cor. O disco amostrado à sua volta é reduzido a uma mediana,
depois uma passagem de corte elimina os píxeis mais afastados dessa mediana, para que um clique
perto de uma aresta não deixe que uma faixa de fundo defina uma referência nem inflacione
o raio de rejeição que dela resulta.

O modelo aprendido é depois reaplicado à própria imagem de onde veio — a única
imagem cuja resposta é conhecida. Um modelo incapaz de classificar a sua própria imagem de
calibração regressa com `acceptable = False` e o motivo, em vez de ser
guardado e falhar em silêncio três dias depois.

`explain(frame, point, config)` é a mesma pipeta usada como sonda: cromaticidade
amostrada, distância a cada referência, veredicto resultante. É o que
torna diagnosticável um sensor que se porta mal, em vez de tudo se resumir a tentativas com
os limiares.

`config.model` vale `None` até ao primeiro clique bem-sucedido, e `analyse` responde então
`not calibrated` em vez de inventar um estado.

O fluxo baseado em ficheiros descrito mais abaixo mantém-se, para o desenvolvimento e para reproduzir um
conjunto de imagens arquivadas.

## Instalação

Adicione este repositório ao HACS como integração personalizada, instale-a, reinicie o Home
Assistant e, em seguida, **Configuração → Dispositivos & serviços → Adicionar integração → Pool Cover
Detection** e escolha a câmara que vê a piscina. O cartão é servido pela
própria integração, pelo que não há nenhum recurso a adicionar à mão.

Cada câmara vigiada recebe sete entidades:

| entidade | o que é |
|---|---|
| `binary_sensor` *Cover deployed* | ativo quando a cobertura está sobre a água, `unknown` enquanto não houver decisão |
| `sensor` *Cover score* | parte da superfície da piscina que corresponde à cor da cobertura |
| `sensor` *Cover type* | que cobertura está sobre a água — `shutter`, `bubble`, `winter` ou `other` — vazio enquanto a piscina está aberta |
| `sensor` *Detection reason* | porque foi decidida a última imagem, ou porque não o foi |
| `number` *Colour tolerance* | a distância aceite a uma cor de referência |
| `camera` *Analysed frame* | a imagem em que o detetor trabalhou, iluminada pelo projetor à noite |
| `camera` *Detection view* | a mesma imagem com os píxeis classificados coloridos |

A primeira medição é feita quando o Home Assistant acaba de arrancar,
não enquanto a entrada está a ser configurada. As câmaras estão muitas vezes ainda a arrancar nesse
momento, e não é precisa nenhuma imagem para criar as entidades — assim, uma câmara lenta deixa
os sensores a indicar que ainda não sabem, em vez de fazer falhar a entrada
e de a pôr a tentar de novo. A tolerância de cor continua editável durante todo esse tempo,
porque é uma definição e não uma leitura.

## Configuração a partir do cartão

Adicione o cartão **Pool Cover** a um painel e escolha a piscina. Tem quatro
modos, e os dois primeiros são toda a configuração:

1. **Pool area** — clique nos cantos da água e depois feche a forma. Mantenha-se
   bem dentro da piscina, longe do rebordo e da faixa onde o céu
   se reflete: é daí que vêm os falsos positivos.
2. **Reference colour** — clique na cobertura. Fazê-lo *dentro* da área da piscina
   significa que está estendida sobre a água; fazê-lo *fora* significa que está arrumada,
   e a água livre é aprendida ao mesmo tempo a partir da zona inteira. O
   clique traz a sua própria etiqueta, pelo que não há estado a declarar nem nada em que
   errar. Uma cor amostrada fora da água é aceite, mas assinalada como
   provisória: uma cobertura enrolada não é iluminada como uma estendida.
3. **View** — a imagem analisada, cobertura a magenta, água a verde, píxeis
   rejeitados a laranja. Uma zona mal colocada vê-se de imediato.
4. **Probe** — clique em qualquer ponto para ler a distância desse ponto a cada
   referência e o veredicto resultante. É o que torna diagnosticável um sensor que se
   porta mal, em vez de tudo se resumir a tentativas.

O cursor de **tolerância** é a folga que o detetor concede: até que distância de uma
cor de referência um píxel pode estar e continuar a contar como essa superfície. Demasiado apertado e
tudo cai em «rejeitado» e a imagem é declarada inutilizável; demasiado largo
e cores estranhas — um céu cinzento sobre a água, folhas molhadas — são contadas como uma
das duas superfícies. O cartão verifica cada novo modelo na imagem de onde foi
aprendido, pelo que uma referência incapaz de classificar a sua própria imagem de calibração é
assinalada em vez de ser guardada em silêncio.

### Imagens noturnas

Se a câmara tiver um projetor, indique a sua entidade à integração: à noite é
ligado, a primeira imagem é descartada enquanto a exposição estabiliza, a
segunda é mantida, e a luz volta a apagar-se — mesmo quando a captura falha.
A cobertura quase nunca se move de noite, pelo que o intervalo noturno é, por omissão, de meia hora
em vez dos cinco minutos usados de dia.

O cartão nunca mostra a transmissão em direto, que depois de escurecer é uma imagem escura em que não
se consegue clicar. Mostra antes a **imagem analisada** — a que foi iluminada. Há dois
botões por cima dos modos. *Measure now* captura uma imagem, analisa-a e
atualiza o estado — o projetor acende-se sozinho depois de escurecer. *Measure with
light* executa a sequência do projetor a pedido, mesmo em pleno dia. Ambos contam
como medições, pelo que uns poucos cliques bastam para confirmar um estado à mão
em vez de esperar pelo ciclo programado seguinte.

Quando o cartão é aberto depois de escurecer com um projetor configurado e ainda sem
imagem, captura sozinho uma imagem iluminada, uma única vez, para que haja de imediato algo utilizável para
contornar e clicar.

Cada falha regressa com um código e uma frase: uma câmara morta di-lo, uma
zona em falta pede que se desenhe uma primeiro, um cartão desatualizado diz que a piscina já não existe.
Nada aparece como «Unknown error». A mensagem é selecionável e tem um
botão **Copy**, pelo que pode ir diretamente para um relatório de erro; num painel
em http simples, onde a API da área de transferência não está disponível, o botão seleciona
antes o texto.

Guardar a partir do cartão — uma área, uma cor, uma tolerância — é aplicado no local
em vez de recarregar a integração. Um recarregamento reconstruiria o
coordenador, deitaria fora a imagem em que se está a trabalhar e voltaria a acender o projetor
no ciclo seguinte, uma vez por cada clique guardado.

## Tutorial: uma piscina, duas coberturas

Uma piscina fechada de duas maneiras: um estore de lamelas brancas no seu
enrolador e, na época, uma cobertura de bolhas azul estendida sobre a água. As
três fotos são cenas inventadas da mesma piscina nos seus três estados:

| água livre | estore fechado | cobertura de bolhas |
|---|---|---|
| <img src="../images/tutorial/photo_open.webp" alt="A piscina aberta, estore enrolado" width="280"> | <img src="../images/tutorial/photo_shutter.webp" alt="A piscina sob o estore branco" width="280"> | <img src="../images/tutorial/photo_bubble.webp" alt="A piscina sob a cobertura de bolhas azul" width="280"> |

Cada captura abaixo é o verdadeiro cartão, executado sobre essas fotos com o
verdadeiro detetor por trás: estados, pontuações e mensagens são os que a
integração calcula. `tools/tutorial_shots.py` volta a gerá-las.

### 1. Contornar a água

*Measure now* dá ao cartão uma imagem onde clicar. No modo *Pool area*, clique
nos cantos da água — aqui seis pontos, afastados da bordadura — e depois em
*Close the area*.

<p align="center"><img src="../images/tutorial/01_pool_area.webp" alt="Contorno da água no modo Pool area" width="560"></p>

### 2. Clicar no estore arrumado

No modo *Reference colour*, escolha **Slatted shutter** em *Cover clicked* e
clique no estore enrolado no enrolador, fora da zona. Um só clique ensina duas
cores: a do estore, de um disco à volta do clique, e a da água nua, de toda a
zona. A cor do estore fica marcada como provisória — enrolado não recebe a luz
como estendido — mas a piscina já se lê *Stored*.

<p align="center"><img src="../images/tutorial/02_colour_stored.webp" alt="Clique no estore enrolado" width="560"></p>

### 3. Clicar no estore sobre a água

Com o estore fechado, clique de novo, desta vez dentro da zona, sempre como
*Slatted shutter*. É esta a referência que conta: aprendida sobre toda a zona,
iluminada como o detetor a verá. A piscina lê-se *Deployed — Slatted shutter*,
100 %.

<p align="center"><img src="../images/tutorial/03_colour_shutter.webp" alt="Clique no estore fechado sobre a água" width="560"></p>

### 4. Uma cobertura nunca ensinada

Coloca-se a cobertura de bolhas. O seu azul profundo não é nem a água nem o
estore branco: 73 % da zona não corresponde a nenhuma referência, e o cartão
responde *Unknown* em vez de adivinhar. No modo *View*, os píxeis rejeitados
saem num laranja baço sobre o azul escuro; *Detection reason* dá as distâncias.

<p align="center"><img src="../images/tutorial/04_bubble_unknown.webp" alt="A cobertura de bolhas, ainda não ensinada, lê-se Unknown" width="560"></p>

### 5. Ensinar a cobertura de bolhas

De volta a *Reference colour*, escolha **Bubble cover** e clique nela sobre a
água. Junta-se como segundo tipo de cobertura: *1 water, 2 slatted shutter, 1
bubble cover*. Uma cor demasiado próxima das referências de outro tipo para se
distinguir delas é recusada, com o motivo, em vez de ser guardada.

<p align="center"><img src="../images/tutorial/05_colour_bubble.webp" alt="A cobertura de bolhas aprendida como segundo tipo" width="560"></p>

### 6. Verificar os três estados

No modo *View*, os píxeis de cobertura ficam a magenta e os de água a verde.
Cada píxel de cobertura vota também no tipo da sua referência mais próxima, e
a maioria dá o nome à cobertura:

| água livre | estore | cobertura de bolhas |
|---|---|---|
| <img src="../images/tutorial/06_view_open.webp" alt="Piscina aberta: Stored" width="280"> | <img src="../images/tutorial/06_view_shutter.webp" alt="Estore: Deployed, Slatted shutter" width="280"> | <img src="../images/tutorial/06_view_bubble.webp" alt="Bolhas: Deployed, Bubble cover" width="280"> |
| *Stored*, 20 % | *Deployed — Slatted shutter*, 100 % | *Deployed — Bubble cover*, 81 % |

O tipo é publicado pelo `sensor` *Cover type* e pelo atributo `cover_type` do
binary sensor, ambos vazios enquanto a piscina está aberta. A vista da casa do
[ElwinTech](https://elwinmage.github.io/elwintech/pt/) lê-o para desenhar a
cobertura certa sobre a piscina.

### 7. Sondar o que parece duvidoso

Com a piscina aberta, a zona funda mostra manchas magenta. *Probe* diz porquê:
essa água escura está a 0,048 da referência da cobertura de bolhas e a 0,073 da
da água. Com 20 % da zona, a piscina ainda se lê *Stored* — o limiar baixo está
nos 35 % — mas é essa a margem a vigiar. Se encolher, afaste o contorno da zona
funda, ou volte a clicar na cobertura arrumada numa imagem da piscina aberta
tirada com essa luz: acrescenta uma referência de água.

<p align="center"><img src="../images/tutorial/07_probe_deep_end.webp" alt="Sonda sobre a água escura da zona funda" width="560"></p>

### 8. Tirar também referências de noite

Tudo o que está acima é de dia. De noite, o projetor da câmara ilumina a
piscina, e as cores mudam com ele: um projetor raramente é de um branco neutro,
a água toma a sua tonalidade, um estore branco toma a cor da lâmpada, e uma
cobertura de bolhas sob um foco não é a mesma que ao sol. As distâncias entre
referências também se deslocam. Numa piscina com uma só cobertura, as
referências de dia aguentaram de noite; com duas coberturas a distinguir, nada
o garante.

Ensine portanto cada estado mais uma vez de noite, com os mesmos cliques:

1. piscina aberta, cobertura arrumada: *Measure with light* — ou abra
   simplesmente o cartão depois de anoitecer, ele tira sozinho uma imagem
   iluminada — e depois, em *Reference colour*, clique na cobertura arrumada
   com o seu tipo. Com ela é aprendida uma referência de água noturna;
2. cada cobertura sobre a água: *Measure with light*, e depois clique nela
   sobre a água com o seu tipo.

Para a piscina acima são seis cliques ao todo, três de dia e três de noite, e
um modelo que reconhece cada estado com as duas luzes. Verifique o resultado no
modo *View* numa imagem iluminada e passe a *Probe* pelo que ficar laranja.

## Desenvolvimento

Os hooks trazem as suas próprias dependências, pelo que um simples `git commit` funciona num
clone acabado de fazer sem instalar nada à mão:

```bash
pip install pre-commit && pre-commit install
```

Os hooks executam o ruff (verificação e formatação) e a suíte de testes completa. A cobertura está
configurada em `pyproject.toml` e a execução **falha abaixo de 100 %**; os relatórios
vão para `reports/` (`coverage.xml` e `htmlcov/`), ignorada pelo git.

```bash
pytest                       # os testes e a cobertura
pre-commit run --all-files   # tudo o que a CI executa
```

As revisões dos hooks não são fixadas à mão: um workflow semanal `pre-commit autoupdate`
abre um pull request com as atualizações, e o dependabot faz o mesmo para
as actions do GitHub e os requisitos pip.

### Workflows

| workflow | o que faz |
|---|---|
| `tests.yaml` | pytest em Python 3.13 e 3.14, cobertura enviada como artefacto |
| `lint.yaml` | todos os hooks de pre-commit, na árvore completa |
| `hassfest.yaml` | validação do manifesto do Home Assistant |
| `hacs.yaml` | validação HACS |
| `release.yaml` | lançado à mão: fixa a versão, cria a tag, anexa `pool_cover.zip` |
| `pre-commit-autoupdate.yaml` | atualização semanal dos hooks, como pull request |

Publicar uma versão é lançar o workflow **Release** a partir do separador Actions com o
número de versão como entrada. Recusa um número mal formado ou já com tag,
escreve a versão em `manifest.json`, faz o commit e depois publica uma release
do GitHub com notas geradas e o pacote que o HACS descarrega. Não há
CHANGELOG neste repositório, pelo que essas notas geradas servem de registo de alterações.

A tag `vX.Y.Z` é criada pela própria release, através da API do GitHub,
em vez de ser enviada como referência: uma regra sobre as tags bloqueia o push, deixando
o caminho da API aberto. O commit, esse, é enviado para o ramo a partir do qual o
workflow foi lançado, pelo que um ramo protegido tem de permitir que o
bot `github-actions` escreva nele.

### Ícones

As imagens de marca estão em `custom_components/pool_cover/brand/` e acompanham
a integração: desde o Home Assistant 2026.3 uma integração personalizada serve as
suas próprias, e as imagens locais têm prioridade sobre o CDN de marcas, pelo que não há nenhum pull
request a fazer a home-assistant/brands.

| ficheiro | tamanho |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | 512 × 256 |
| `logo@2x.png` | 1024 × 512 |
| `dark_logo.png`, `dark_logo@2x.png` | o mesmo logótipo, aclarado para fundos escuros |

Para as regenerar:

```bash
python3 tools/make_brand_icons.py custom_components/pool_cover/brand
```

O desenho é construído com primitivas — uma piscina vista de cima, metade água livre
e metade sob a cobertura de bolhas, que é a distinção que a integração
comunica. Cores e proporções são constantes no topo do script, pelo que uma
paleta diferente é uma alteração de uma linha. Nada é retirado de um logótipo
de terceiros.
