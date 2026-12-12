<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../custom_components/pool_cover/brand/dark_logo.png">
    <img src="../../custom_components/pool_cover/brand/logo.png" alt="Pool Cover Detection" width="420">
  </picture>
</p>

# Pool Cover Detection
> <a href="https://elwinmage.github.io/elwintech/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Fait partie d'[**ElwinTech**](https://elwinmage.github.io/elwintech/) — toute la maison dans Home Assistant, avec sa vue 3D animée : bâtiment, eau, aquarium, entretien et infrastructure.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/commits/main)
[![tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/tests.yaml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/tests.yaml)
[![hassfest](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hassfest.yaml?branch=main&style=flat-square&label=hassfest)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hassfest.yaml)
[![HACS](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hacs.yaml?branch=main&style=flat-square&label=HACS)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hacs.yaml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Langues disponibles :**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](../es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Dites à Home Assistant si la bâche de la piscine est **déroulée sur l'eau** ou
**rangée**, avec rien d'autre qu'une image d'une caméra qui surveille déjà
la piscine.

Pas de matériel en plus, pas de capteur de contact : la décision se prend sur la couleur de la
surface de l'eau.

<p align="center">
  <img src="../images/detection.webp" alt="Une image inventée avec la bâche sur la moitié du bassin, et la vue de détection de l'intégration" width="860">
</p>

*À gauche : une image inventée, la bâche déroulée sur la moitié du bassin. À droite : la* Vue de détection *de l'intégration — bâche en magenta, eau en vert, pixels rejetés en orange.*

## Fonctionnement

Chaque pixel de la surface du bassin est classé par rapport à deux couleurs de référence
apprises à la calibration — l'eau nue et la bâche — exprimées comme des
centroïdes dans le plan de chromaticité normalisée :

```
r, g = R, G / (R + G + B)
```

Normaliser par l'énergie totale rend la comparaison insensible à l'exposition
globale de la caméra. C'est ce qui permet à une seule paire de références de servir
à la fois de jour et sur une image de nuit éclairée au projecteur : sur le bassin de référence, des centroïdes
appris sur une image *de jour* classent une image *de nuit* sans aucun faux
positif.

Apprendre les références plutôt que coder une formule en dur est aussi ce qui rend
le détecteur utilisable ailleurs que sur un seul bassin. Mesuré sur l'installation de référence :

| paire | distance dans le plan (r, g) |
|---|---|
| eau ↔ bâche à bulles bleue | 0,063 (jour), 0,057 (nuit) |
| eau ↔ blanc pur | 0,121 (jour), 0,061 (nuit) |

Un volet à lames blanc se trouve deux fois plus loin de cette eau que la bâche
bleue, donc il se sépare au moins aussi bien. Rien dans le code ne suppose une
couleur de bâche particulière.

Un pixel plus éloigné que `reject_distance` des *deux* centroïdes n'appartient à aucune
des deux surfaces : feuilles flottantes, mousse, reflet d'un ciel clair. Ceux-là sont
écartés du vote, et une zone où ils s'accumulent trop est
déclarée inutilisable plutôt que décidée sur le reste. Les pixels brûlés
— le reflet spéculaire du projecteur sur l'eau — ou non éclairés sont
retirés avant cela.

### Seule l'eau vote

Une version antérieure recoupait l'eau avec une seconde zone posée sur
l'enrouleur, qui porte le signal inverse. Elle a été abandonnée : l'enrouleur
est sur roulettes. Une zone qui peut sortir du cadre n'est pas une référence.

La bande morte de l'hystérésis est donc le principal garde-fou qui reste. Y rester
n'est pas une raison pour continuer indéfiniment à répondre d'après une vieille mesure : après
quelques images indécidables d'affilée, `tracker.py` répond inconnu plutôt que
de deviner.

Une zone `cover_sample` peut toujours être placée sur la bâche rangée, mais elle ne
vote jamais — elle ne sert qu'à la calibration, et seulement tant qu'aucune image de la bâche
déroulée sur l'eau n'est disponible.

### Calibrer en cliquant

L'intégration est faite pour être calibrée depuis une carte Lovelace plutôt que
depuis un fichier JSON, donc le moteur expose déjà ce dont une telle carte a besoin.

`learn_from_click(frame, point, config)` apprend une référence à partir d'un seul
clic sur la bâche, et le clic porte sa propre étiquette : tomber dans une
zone d'eau signifie que la bâche est posée sur l'eau, tomber en dehors signifie qu'elle
est rangée. Dans ce second cas, les deux références sont apprises d'un coup — celle de
l'eau à partir de toute la zone, des dizaines de milliers de pixels, et non d'un
disque. Pas de question « quel est cet état ? » à laquelle répondre, donc pas de mauvaise réponse.

Un clic n'est pas une couleur. Le disque échantillonné autour de lui est réduit à une médiane,
puis une passe d'élagage retire les pixels les plus éloignés de cette médiane, de sorte qu'un clic
près d'un bord ne peut pas laisser une frange de fond définir une référence ni gonfler
le rayon de rejet qui en découle.

Le modèle appris est ensuite rejoué sur l'image même dont il vient — la seule
image dont on connaît la réponse. Un modèle incapable de classer sa propre image de
calibration revient avec `acceptable = False` et la raison, au lieu d'être
enregistré et d'échouer en silence trois jours plus tard.

`explain(frame, point, config)` est la même pipette utilisée comme sonde : chromaticité
échantillonnée, distance à chaque référence, verdict qui en résulte. C'est ce qui
rend un capteur défaillant diagnosticable, plutôt qu'affaire de tâtonnements sur
des seuils.

`config.model` vaut `None` jusqu'au premier clic réussi, et `analyse` répond alors
`not calibrated` plutôt que d'inventer un état.

Le fonctionnement par fichiers décrit plus bas demeure, pour le développement et pour rejouer un
jeu d'images archivées.

## Installation

Ajoutez ce dépôt à HACS comme intégration personnalisée, installez-la, redémarrez Home
Assistant, puis **Paramètres → Appareils et services → Ajouter une intégration → Pool Cover
Detection** et choisissez la caméra qui voit la piscine. La carte est servie par
l'intégration elle-même, donc il n'y a aucune ressource à ajouter à la main.

Chaque caméra surveillée reçoit sept entités :

| entité | ce que c'est |
|---|---|
| `binary_sensor` *Bâche déployée* | actif quand la bâche est sur l'eau, `unknown` tant que c'est indécis |
| `sensor` *Score de bâche* | part de la surface du bassin qui correspond à la couleur de la bâche |
| `sensor` *Type de couverture* | la couverture posée sur l'eau — `shutter` (volet roulant), `bubble` (bâche à bulles), `winter` (bâche d'hiver) ou `other` — vide quand le bassin est ouvert |
| `sensor` *Raison de la détection* | pourquoi la dernière image a été décidée, ou pourquoi elle ne l'a pas été |
| `number` *Tolérance de couleur* | la distance acceptée à une couleur de référence |
| `camera` *Image analysée* | l'image sur laquelle le détecteur a travaillé, éclairée par le projecteur la nuit |
| `camera` *Vue de détection* | la même image avec les pixels classés teintés |

La première mesure est prise une fois que Home Assistant a fini de démarrer,
et non pendant la mise en place de l'entrée. Les caméras sont souvent encore en train de monter à
ce moment-là, et aucune image n'est nécessaire pour créer les entités — une caméra lente laisse donc
les capteurs répondre qu'ils ne savent pas encore, au lieu de faire échouer l'entrée
et de la renvoyer en nouvelle tentative. La tolérance de couleur reste modifiable tout du long,
puisque c'est un réglage et non une mesure.

## Mise en place depuis la carte

Ajoutez la carte **Pool Cover** à un tableau de bord et choisissez le bassin. Elle a quatre
modes, et les deux premiers font toute la mise en place :

1. **Pool area** (zone du bassin) — cliquez les coins de l'eau, puis fermez la forme. Restez
   bien à l'intérieur du bassin, loin de la margelle et de la bande où le ciel
   se reflète : c'est de là que viennent les faux positifs.
2. **Reference colour** (couleur de référence) — cliquez sur la bâche. La cliquer *dans* la zone du bassin
   signifie qu'elle est posée sur l'eau ; la cliquer *en dehors* signifie qu'elle est rangée,
   et l'eau nue est apprise en même temps à partir de toute la zone. Le
   clic porte sa propre étiquette, donc il n'y a aucun état à déclarer et rien à
   rater. Une couleur échantillonnée hors de l'eau est acceptée mais signalée comme
   provisoire : une bâche enroulée n'est pas éclairée comme une bâche à plat.
3. **View** (vue) — l'image analysée, la bâche en magenta, l'eau en vert, les pixels
   rejetés en orange. Une zone mal placée se voit tout de suite.
4. **Probe** (sonde) — cliquez n'importe où pour lire la distance de ce point à chaque
   référence et le verdict qui en résulte. C'est ce qui rend un capteur
   défaillant diagnosticable plutôt qu'affaire de tâtonnements.

Le curseur de **tolérance** est la marge que le détecteur s'accorde : à quelle distance d'une
couleur de référence un pixel peut se trouver tout en étant compté comme cette surface. Trop serrée,
tout tombe en « rejeté » et l'image est déclarée inutilisable ; trop large,
des couleurs étrangères — un ciel gris sur l'eau, des feuilles mouillées — sont comptées comme l'une
des deux surfaces. La carte vérifie tout nouveau modèle sur l'image dont il a été
appris, donc une référence incapable de classer sa propre image de calibration est
signalée plutôt qu'enregistrée en silence.

### Images de nuit

Si la caméra a un projecteur, donnez son entité à l'intégration : la nuit, il
est allumé, la première image est jetée le temps que l'exposition se stabilise, la
deuxième est gardée, et la lumière s'éteint — y compris quand la capture échoue.
La bâche ne bouge presque jamais la nuit, donc l'intervalle de nuit vaut par défaut une demi-heure
au lieu des cinq minutes utilisées de jour.

La carte ne montre jamais le flux en direct, qui après la tombée de la nuit est une image sombre sur laquelle on
ne peut pas cliquer. Elle montre à la place l'**image analysée** — celle qui est éclairée. Deux
boutons se trouvent au-dessus des modes. *Measure now* prend une image, l'analyse et
met l'état à jour — le projecteur se déclenche de lui-même après la tombée de la nuit. *Measure with
light* lance la séquence du projecteur à la demande, en plein jour aussi. Les deux comptent
comme des mesures, donc deux ou trois clics suffisent pour confirmer un état à la main
plutôt que d'attendre le prochain cycle programmé.

Quand la carte est ouverte de nuit avec un projecteur configuré et aucune image
disponible, elle prend d'elle-même une image éclairée, une seule fois, pour qu'il y ait quelque chose d'utilisable à
détourer et à cliquer tout de suite.

Chaque échec revient avec un code et une phrase : une caméra morte le dit, une
zone manquante dit d'en dessiner une d'abord, une carte périmée dit que le bassin n'existe plus.
Rien ne remonte sous la forme « Unknown error ». Le message est sélectionnable et porte un
bouton **Copy**, pour pouvoir partir tout droit dans un ticket ; sur un tableau de bord en
http simple, où l'API du presse-papiers est indisponible, le bouton sélectionne le texte
à la place.

Un enregistrement depuis la carte — une zone, une couleur, une tolérance — est appliqué sur place
plutôt qu'en rechargeant l'intégration. Un rechargement reconstruirait le
coordinateur, jetterait l'image en cours de travail et rallumerait le projecteur
au cycle suivant, une fois par clic enregistré.

## Tutoriel : un bassin, deux couvertures

Un bassin fermé de deux façons : un volet roulant à lames blanches sur son
enrouleur, et une bâche à bulles bleue posée sur l'eau en saison. Les trois
photos sont des scènes inventées du même bassin, dans ses trois états :

| eau libre | volet fermé | bâche à bulles |
|---|---|---|
| <img src="../images/tutorial/photo_open.webp" alt="Le bassin ouvert, volet enroulé" width="280"> | <img src="../images/tutorial/photo_shutter.webp" alt="Le bassin sous le volet blanc" width="280"> | <img src="../images/tutorial/photo_bubble.webp" alt="Le bassin sous la bâche à bulles bleue" width="280"> |

Chaque capture ci-dessous est la vraie carte, passée sur ces photos avec le
vrai détecteur derrière : états, scores et messages sont ceux que calcule
l'intégration. `tools/tutorial_shots.py` les régénère.

### 1. Détourer l'eau

*Measure now* donne à la carte une image sur laquelle cliquer. En mode *Pool
area*, cliquez les coins de l'eau — ici six points, à l'écart de la margelle —
puis *Close the area*.

<p align="center"><img src="../images/tutorial/01_pool_area.webp" alt="Détourage de l'eau en mode Pool area" width="560"></p>

### 2. Cliquer le volet rangé

En mode *Reference colour*, choisissez **Slatted shutter** dans *Cover
clicked*, puis cliquez le volet enroulé sur son enrouleur, hors de la zone. Un
seul clic apprend deux couleurs : celle du volet, sur un disque autour du clic,
et celle de l'eau nue, sur toute la zone. La couleur du volet est signalée
comme provisoire — un volet enroulé n'est pas éclairé comme un volet à plat —
mais le bassin se lit déjà *Stored*.

<p align="center"><img src="../images/tutorial/02_colour_stored.webp" alt="Clic sur le volet enroulé" width="560"></p>

### 3. Cliquer le volet sur l'eau

Une fois le volet fermé, cliquez-le de nouveau, dans la zone cette fois,
toujours comme *Slatted shutter*. C'est la référence qui compte : apprise sur
toute la zone, éclairée comme le détecteur la verra. Le bassin se lit
*Deployed — Slatted shutter*, 100 %.

<p align="center"><img src="../images/tutorial/03_colour_shutter.webp" alt="Clic sur le volet fermé sur l'eau" width="560"></p>

### 4. Une couverture jamais apprise

La bâche à bulles est posée. Son bleu profond n'est ni l'eau ni le volet blanc :
73 % de la zone ne correspond à aucune référence, et la carte répond *Unknown*
plutôt que de deviner. En mode *View*, les pixels rejetés ressortent d'un
orange terne sur le bleu sombre ; *Raison de la détection* donne les distances.

<p align="center"><img src="../images/tutorial/04_bubble_unknown.webp" alt="La bâche à bulles, pas encore apprise, se lit Unknown" width="560"></p>

### 5. Apprendre la bâche à bulles

De retour en *Reference colour*, choisissez **Bubble cover** et cliquez-la sur
l'eau. Elle s'ajoute comme deuxième type de couverture : *1 water, 2 slatted
shutter, 1 bubble cover*. Une couleur trop proche des références d'un autre type
pour s'en distinguer est refusée, avec la raison, au lieu d'être enregistrée.

<p align="center"><img src="../images/tutorial/05_colour_bubble.webp" alt="La bâche à bulles apprise comme deuxième type" width="560"></p>

### 6. Vérifier les trois états

En mode *View*, les pixels de couverture sont en magenta, ceux d'eau en vert.
Chaque pixel de couverture vote aussi pour le type de sa référence la plus
proche, et la majorité nomme la couverture :

| eau libre | volet | bâche à bulles |
|---|---|---|
| <img src="../images/tutorial/06_view_open.webp" alt="Bassin ouvert : Stored" width="280"> | <img src="../images/tutorial/06_view_shutter.webp" alt="Volet : Deployed, Slatted shutter" width="280"> | <img src="../images/tutorial/06_view_bubble.webp" alt="Bâche : Deployed, Bubble cover" width="280"> |
| *Stored*, 20 % | *Deployed — Slatted shutter*, 100 % | *Deployed — Bubble cover*, 81 % |

Le type est publié par le `sensor` *Type de couverture* et par l'attribut
`cover_type` du binary sensor, tous deux vides quand le bassin est ouvert. La
vue maison d'[ElwinTech](https://elwinmage.github.io/elwintech/) s'en sert pour
dessiner la bonne couverture sur le bassin.

### 7. Sonder ce qui paraît douteux

Sur le bassin ouvert, la fosse présente des plaques magenta. *Probe* dit
pourquoi : cette eau sombre est à 0,048 de la référence de la bâche à bulles et
à 0,073 de celle de l'eau. À 20 % de la zone, le bassin se lit encore *Stored* —
le seuil bas est à 35 % — mais c'est la marge à surveiller. Si elle se réduit,
écartez le détourage de la fosse, ou recliquez la couverture rangée sur une
image du bassin ouvert prise dans cette lumière : cela ajoute une référence
d'eau.

<p align="center"><img src="../images/tutorial/07_probe_deep_end.webp" alt="Sonde sur l'eau sombre de la fosse" width="560"></p>

### 8. Prendre aussi des références de nuit

Tout ce qui précède est de jour. La nuit, le projecteur de la caméra éclaire
le bassin, et les couleurs changent avec lui : un projecteur est rarement d'un
blanc neutre, l'eau prend sa teinte, un volet blanc prend la couleur de la
lampe, et une bâche à bulles sous un spot n'est pas la bâche à bulles au soleil.
Les distances entre références bougent aussi. Sur un bassin à une seule
couverture, des références de jour ont tenu la nuit ; avec deux couvertures à
distinguer, rien ne le garantit.

Apprenez donc chaque état une fois de plus de nuit, avec les mêmes clics :

1. bassin ouvert, couverture rangée : *Measure with light* — ou ouvrez
   simplement la carte après la tombée de la nuit, elle prend d'elle-même une
   image éclairée — puis, en *Reference colour*, cliquez la couverture rangée
   avec son type. Une référence d'eau de nuit est apprise avec elle ;
2. chaque couverture sur l'eau : *Measure with light*, puis cliquez-la sur l'eau
   avec son type.

Pour le bassin ci-dessus, cela fait six clics en tout, trois de jour et trois
de nuit, et un modèle qui reconnaît chaque état sous les deux lumières. Vérifiez
le résultat en mode *View* sur une image éclairée, et passez la *Probe* sur ce
qui reste orange.

## Développement

Les hooks apportent leurs propres dépendances, donc un simple `git commit` fonctionne sur une
copie fraîche sans rien installer à la main :

```bash
pip install pre-commit && pre-commit install
```

Les hooks lancent ruff (contrôle et formatage) et toute la suite de tests. La couverture est
configurée dans `pyproject.toml` et l'exécution **échoue sous 100 %** ; les rapports
arrivent dans `reports/` (`coverage.xml` et `htmlcov/`), ignoré par git.

```bash
pytest                       # les tests et la couverture
pre-commit run --all-files   # tout ce que lance la CI
```

Les versions des hooks ne sont pas figées à la main : un workflow hebdomadaire `pre-commit autoupdate`
ouvre une pull request avec les montées de version, et dependabot fait de même pour
les actions GitHub et les dépendances pip.

### Workflows

| workflow | ce qu'il fait |
|---|---|
| `tests.yaml` | pytest sur Python 3.13 et 3.14, couverture déposée en artefact |
| `lint.yaml` | tous les hooks pre-commit, sur tout l'arbre |
| `hassfest.yaml` | validation du manifeste Home Assistant |
| `hacs.yaml` | validation HACS |
| `release.yaml` | lancé à la main : fixe la version, pose le tag, attache `pool_cover.zip` |
| `pre-commit-autoupdate.yaml` | montée hebdomadaire des hooks, en pull request |

Publier une version, c'est lancer le workflow **Release** depuis l'onglet Actions avec le
numéro de version en entrée. Il refuse un numéro mal formé ou déjà tagué,
écrit la version dans `manifest.json`, commite, puis publie une release
GitHub avec des notes générées et l'archive que HACS télécharge. Il n'y a pas de
CHANGELOG dans ce dépôt, donc ces notes générées en tiennent lieu.

Le tag `vX.Y.Z` est créé par la release elle-même, par l'API GitHub,
et non poussé comme une référence : une règle sur les tags bloque le push tout en laissant
le chemin de l'API ouvert. Le commit, lui, est poussé sur la branche d'où le
workflow a été lancé, donc une branche protégée doit laisser le
bot `github-actions` y écrire.

### Icônes

Les images de marque sont dans `custom_components/pool_cover/brand/` et voyagent avec
l'intégration : depuis Home Assistant 2026.3, une intégration personnalisée sert les
siennes, et les images locales passent avant le CDN des marques, donc il n'y a aucune pull
request à faire vers home-assistant/brands.

| fichier | taille |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | 512 × 256 |
| `logo@2x.png` | 1024 × 512 |
| `dark_logo.png`, `dark_logo@2x.png` | le même logotype, éclairci pour les fonds sombres |

Pour les régénérer :

```bash
python3 tools/make_brand_icons.py custom_components/pool_cover/brand
```

Le dessin est construit à partir de primitives — un bassin vu du dessus, moitié eau libre
et moitié sous la bâche à bulles, ce qui est la distinction que l'intégration
rapporte. Les couleurs et les proportions sont des constantes en tête du script, donc une
autre palette se change en une ligne. Rien n'est repris d'un logo
tiers.
