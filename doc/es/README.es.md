<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../custom_components/pool_cover/brand/dark_logo.png">
    <img src="../../custom_components/pool_cover/brand/logo.png" alt="Pool Cover Detection" width="420">
  </picture>
</p>

# Pool Cover Detection
> <a href="https://elwinmage.github.io/elwintech/es/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Forma parte de [**ElwinTech**](https://elwinmage.github.io/elwintech/es/) — toda la casa en Home Assistant, con su vista 3D animada: edificio, agua, acuario, mantenimiento e infraestructura.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-pool-cover-component.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component/commits/main)
[![tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/tests.yaml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/tests.yaml)
[![hassfest](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hassfest.yaml?branch=main&style=flat-square&label=hassfest)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hassfest.yaml)
[![HACS](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-pool-cover-component/hacs.yaml?branch=main&style=flat-square&label=HACS)](https://github.com/Elwinmage/ha-pool-cover-component/actions/workflows/hacs.yaml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-pool-cover-component)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Idiomas disponibles:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](../fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](../../README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](../de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](../pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](../pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](../it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](../nl/README.nl.md)

Indique a Home Assistant si la cubierta de la piscina está **extendida sobre el agua** o
**recogida**, sin más que una imagen de una cámara que ya
vigila la piscina.

Sin hardware adicional, sin sensor de contacto: la decisión se toma a partir del color de la
superficie del agua.

> La interfaz de la integración existe en inglés y en francés, y la de la tarjeta en inglés. Los nombres de entidades y de botones se citan aquí en inglés, tal como aparecen.

<p align="center">
  <img src="../images/detection.webp" alt="Una imagen inventada con la cubierta sobre la mitad de la piscina, y la vista de detección de la integración" width="860">
</p>

*A la izquierda: una imagen inventada, con la cubierta extendida sobre la mitad de la piscina. A la derecha: la* Detection view *de la integración — cubierta en magenta, agua en verde, píxeles rechazados en naranja.*

## Cómo funciona

Cada píxel de la superficie de la piscina se clasifica frente a dos colores de referencia
aprendidos durante la calibración — el agua sola y la cubierta — expresados como
centroides en el plano de cromaticidad normalizada:

```
r, g = R, G / (R + G + B)
```

Normalizar por la energía total hace que la comparación sea insensible a la exposición
global de la cámara. Eso es lo que permite que un único par de referencias sirva
tanto de día como en una imagen nocturna iluminada con foco: en la piscina de referencia, unos centroides
aprendidos de una imagen *de día* clasifican una imagen *de noche* sin ningún falso
positivo.

Aprender las referencias en lugar de fijar una fórmula en el código es también lo que hace
que el detector sirva más allá de una sola piscina. Medido en la instalación de referencia:

| par | distancia en el plano (r, g) |
|---|---|
| agua ↔ cubierta de burbujas azul | 0,063 (día), 0,057 (noche) |
| agua ↔ blanco puro | 0,121 (día), 0,061 (noche) |

Una persiana de lamas blanca queda el doble de lejos de esa agua que la cubierta
azul, así que se separa al menos igual de bien. Nada en el código presupone un
color de cubierta concreto.

Un píxel que está más lejos que `reject_distance` de *ambos* centroides no pertenece a ninguna
de las dos superficies: hojas flotantes, espuma, el reflejo de un cielo claro. Esos se
excluyen de la votación, y una región donde se acumulan demasiados se
declara inutilizable en lugar de decidirse con el resto. Los píxeles quemados
— el reflejo especular del foco en el agua — o sin iluminar se
descartan antes.

### Solo vota el agua

Una versión anterior contrastaba el agua con una segunda región sobre el
enrollador, que lleva la señal contraria. Se abandonó: el enrollador
va sobre ruedas. Una región que puede salirse del encuadre no es una referencia.

La banda muerta de la histéresis es, por tanto, la principal salvaguarda que queda. Permanecer
en ella no es motivo para seguir respondiendo indefinidamente con una medida antigua: tras
unas cuantas imágenes indecidibles seguidas, `tracker.py` responde desconocido en lugar de
adivinar.

Aún puede colocarse una región `cover_sample` sobre la cubierta recogida, pero nunca
vota — solo alimenta la calibración, y solo hasta que haya una imagen de la cubierta
extendida sobre el agua.

### Calibrar haciendo clic

La integración está pensada para calibrarse desde una tarjeta Lovelace y no
desde un archivo JSON, así que el motor ya expone lo que una tarjeta así necesita.

`learn_from_click(frame, point, config)` aprende una referencia a partir de un solo
clic en la cubierta, y el clic lleva su propia etiqueta: caer dentro de una
región de agua significa que la cubierta está sobre el agua, caer fuera significa que
está recogida. En ese segundo caso se aprenden las dos referencias a la vez — la del
agua a partir de toda la región, decenas de miles de píxeles, y no de un
disco. No hay que responder a ninguna pregunta de «¿qué estado es este?», así que no hay respuesta equivocada.

Un clic no es un color. El disco muestreado a su alrededor se reduce a una mediana,
y después una pasada de recorte descarta los píxeles más alejados de esa mediana, de modo que un clic
cerca de un borde no puede dejar que una franja de fondo defina una referencia ni infle
el radio de rechazo que se deriva de ella.

El modelo aprendido se vuelve a aplicar después sobre la misma imagen de la que salió — la única
imagen cuya respuesta se conoce. Un modelo que no puede clasificar su propia imagen de
calibración vuelve con `acceptable = False` y el motivo, en lugar de
guardarse y fallar en silencio tres días después.

`explain(frame, point, config)` es la misma pipeta usada como sonda: cromaticidad
muestreada, distancia a cada referencia, veredicto resultante. Eso es lo que
hace que un sensor que se comporta mal sea diagnosticable, y no cuestión de ir probando
umbrales.

`config.model` vale `None` hasta el primer clic con éxito, y `analyse` responde entonces
`not calibrated` en lugar de inventarse un estado.

El flujo basado en archivos descrito más abajo se mantiene, para el desarrollo y para volver a pasar un
conjunto de imágenes archivadas.

## Instalación

Añada este repositorio a HACS como integración personalizada, instálela, reinicie Home
Assistant y después **Configuración → Dispositivos y servicios → Añadir integración → Pool Cover
Detection**, y elija la cámara que ve la piscina. La tarjeta la sirve la
propia integración, así que no hay ningún recurso que añadir a mano.

Cada cámara vigilada recibe seis entidades:

| entidad | qué es |
|---|---|
| `binary_sensor` *Cover deployed* | activo cuando la cubierta está sobre el agua, `unknown` mientras no se decide |
| `sensor` *Cover score* | parte de la superficie de la piscina que coincide con el color de la cubierta |
| `sensor` *Detection reason* | por qué se decidió la última imagen, o por qué no |
| `number` *Colour tolerance* | la distancia aceptada a un color de referencia |
| `camera` *Analysed frame* | la imagen con la que trabajó el detector, iluminada por el foco de noche |
| `camera` *Detection view* | la misma imagen con los píxeles clasificados teñidos |

La primera medida se toma cuando Home Assistant ha terminado de arrancar,
no mientras se configura la entrada. Las cámaras a menudo aún están arrancando en
ese momento, y no hace falta ninguna imagen para crear las entidades — así, una cámara lenta deja
los sensores indicando que todavía no saben, en lugar de hacer fallar la entrada
y mandarla a reintentar. La tolerancia de color sigue siendo editable todo el tiempo,
puesto que es un ajuste y no una lectura.

## Configuración desde la tarjeta

Añada la tarjeta **Pool Cover** a un panel y elija la piscina. Tiene cuatro
modos, y los dos primeros son toda la configuración:

1. **Pool area** — haga clic en las esquinas del agua y después cierre la forma. Quédese
   bien dentro de la piscina, lejos del borde y de la franja donde se refleja
   el cielo: de ahí vienen los falsos positivos.
2. **Reference colour** — haga clic en la cubierta. Hacerlo *dentro* de la zona de la piscina
   significa que está sobre el agua; hacerlo *fuera* significa que está recogida,
   y el agua sola se aprende de toda la región al mismo tiempo. El
   clic lleva su propia etiqueta, así que no hay ningún estado que declarar ni nada en que
   equivocarse. Un color muestreado fuera del agua se acepta, pero marcado como
   provisional: una cubierta enrollada no está iluminada como una extendida.
3. **View** — la imagen analizada, la cubierta en magenta, el agua en verde, los píxeles
   rechazados en naranja. Una región mal colocada se ve de inmediato.
4. **Probe** — haga clic en cualquier punto para leer la distancia de ese punto a cada
   referencia y el veredicto resultante. Esto es lo que hace que un sensor que se
   comporta mal sea diagnosticable en lugar de cuestión de adivinar.

El deslizador de **tolerancia** es el margen que se concede el detector: a qué distancia de un
color de referencia puede estar un píxel y seguir contando como esa superficie. Demasiado ajustado y
todo cae en «rechazado» y la imagen se declara inutilizable; demasiado amplio
y colores ajenos — un cielo gris sobre el agua, hojas mojadas — se cuentan como una
de las dos superficies. La tarjeta comprueba cualquier modelo nuevo con la imagen de la que se
aprendió, así que una referencia que no puede clasificar su propia imagen de calibración se
señala en lugar de guardarse en silencio.

### Imágenes nocturnas

Si la cámara tiene un foco, indique su entidad a la integración: de noche se
enciende, la primera imagen se desecha mientras se estabiliza la exposición, la
segunda se conserva y la luz se apaga — también cuando la captura falla.
La cubierta casi nunca se mueve de noche, así que el intervalo nocturno es por defecto de media
hora en lugar de los cinco minutos usados de día.

La tarjeta nunca muestra el vídeo en directo, que al anochecer es una imagen oscura en la que no
se puede hacer clic. Muestra en su lugar la **imagen analizada** — la iluminada. Hay dos
botones sobre los modos. *Measure now* toma una imagen, la analiza y
actualiza el estado — el foco se enciende solo cuando ha anochecido. *Measure with
light* ejecuta la secuencia del foco a petición, también a plena luz del día. Los dos cuentan
como medidas, así que un par de clics basta para confirmar un estado a mano
en lugar de esperar al siguiente ciclo programado.

Cuando la tarjeta se abre de noche con un foco configurado y sin ninguna imagen
todavía, toma por sí misma una imagen iluminada, una sola vez, para que haya algo utilizable que
contornear y en lo que hacer clic de inmediato.

Cada fallo vuelve con un código y una frase: una cámara muerta lo dice, una
región que falta pide dibujar una primero, una tarjeta desfasada dice que la piscina ya no existe.
Nada aparece como «Unknown error». El mensaje se puede seleccionar y lleva un
botón **Copy**, para poder pegarlo directamente en una incidencia; en un panel
http simple, donde la API del portapapeles no está disponible, el botón selecciona el texto
en su lugar.

Guardar desde la tarjeta — una zona, un color, una tolerancia — se aplica en el momento
en lugar de recargar la integración. Una recarga reconstruiría el
coordinador, tiraría la imagen con la que se está trabajando y volvería a encender el foco
en el ciclo siguiente, una vez por cada clic guardado.

## Desarrollo

Los hooks traen sus propias dependencias, así que un simple `git commit` funciona en una
copia recién clonada sin instalar nada a mano:

```bash
pip install pre-commit && pre-commit install
```

Los hooks ejecutan ruff (comprobación y formato) y toda la batería de pruebas. La cobertura se
configura en `pyproject.toml` y la ejecución **falla por debajo del 100 %**; los informes
quedan en `reports/` (`coverage.xml` y `htmlcov/`), ignorado por git.

```bash
pytest                       # las pruebas y la cobertura
pre-commit run --all-files   # todo lo que ejecuta la CI
```

Las revisiones de los hooks no se fijan a mano: un workflow semanal `pre-commit autoupdate`
abre una pull request con las subidas de versión, y dependabot hace lo mismo con
las acciones de GitHub y los requisitos de pip.

### Workflows

| workflow | qué hace |
|---|---|
| `tests.yaml` | pytest en Python 3.13 y 3.14, cobertura subida como artefacto |
| `lint.yaml` | todos los hooks de pre-commit, sobre todo el árbol |
| `hassfest.yaml` | validación del manifiesto de Home Assistant |
| `hacs.yaml` | validación de HACS |
| `release.yaml` | se lanza a mano: fija la versión, pone la etiqueta, adjunta `pool_cover.zip` |
| `pre-commit-autoupdate.yaml` | subida semanal de los hooks, como pull request |

Publicar una versión es lanzar el workflow **Release** desde la pestaña Actions con el
número de versión como entrada. Rechaza un número mal formado o ya etiquetado,
escribe la versión en `manifest.json`, hace el commit y después publica una release
de GitHub con notas generadas y el paquete que descarga HACS. No hay
CHANGELOG en este repositorio, así que esas notas generadas hacen de registro de cambios.

La etiqueta `vX.Y.Z` la crea la propia release, mediante la API de GitHub,
y no se sube como una referencia: una regla sobre las etiquetas bloquea el push y deja
abierta la vía de la API. El commit, en cambio, se sube a la rama desde la que se
lanzó el workflow, así que una rama protegida tiene que dejar que el
bot `github-actions` escriba en ella.

### Iconos

Las imágenes de marca están en `custom_components/pool_cover/brand/` y viajan con
la integración: desde Home Assistant 2026.3, una integración personalizada sirve las
suyas, y las imágenes locales tienen prioridad sobre la CDN de marcas, así que no hay ninguna pull
request que hacer a home-assistant/brands.

| archivo | tamaño |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | 512 × 256 |
| `logo@2x.png` | 1024 × 512 |
| `dark_logo.png`, `dark_logo@2x.png` | el mismo logotipo, aclarado para fondos oscuros |

Para regenerarlas:

```bash
python3 tools/make_brand_icons.py custom_components/pool_cover/brand
```

El dibujo se construye con primitivas — una piscina vista desde arriba, mitad agua libre
y mitad bajo la cubierta de burbujas, que es la distinción que señala la
integración. Los colores y las proporciones son constantes al principio del script, así que
otra paleta es un cambio de una línea. No se ha tomado nada de un logotipo
de terceros.
