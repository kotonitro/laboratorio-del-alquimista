# ⚗ Laboratorio del Alquimista

Automatizador de alquimia para **Kingdom Come: Deliverance II** (un solo jugador) en Windows.
Eliges una poción de un recetario, pulsas **Iniciar** y la app hace la poción en la mesa de
alquimia: elige los ingredientes, gira la cámara hacia cada utensilio, pulsa las teclas y
espera las animaciones. **F12** lo detiene todo en cualquier momento.

> **Estado: v0.1.0, en pruebas.** El flujo completo funciona en simulación y casi todo
> está confirmado en el juego, pero todavía no ha salido ninguna poción de principio a fin.
> Ver [Estado del proyecto](#estado-del-proyecto).

---

## El problema

En KCD2 la alquimia es un minijuego manual y repetitivo. Para cada poción hay que:

1. Abrir la lista *«¿Qué ingredientes voy a usar en la pócima?»*, bajar con **S** hasta cada
   ingrediente, seleccionarlo con **E** y confirmar con **X**.
2. **Mirar** cada utensilio de la mesa en primera persona (jarras de agua, vino, aguardiente
   y aceite, sacos de hierbas, caldero, plato, mortero, frasco, alambique) y pulsar **E**.
3. Bajar el caldero con **X**, contar el tiempo exacto (**10 s por vuelta**; un segundo de
   más o de menos baja la calidad), usar el fuelle (**Q**) cuando la receta pide fuego potente
   y volver a subirlo.
4. Moler en el mortero, verter en el caldero y llenar el frasco manteniendo **E**, o pasarlo
   por el alambique.

Hacer decenas de pociones así es lento y es fácil equivocarse con un tiempo o un ingrediente.

## Por qué no basta con un macro de teclas

Automatizarlo tiene varias trampas que fueron saliendo en las pruebas:

| Problema | Por qué complica | Cómo se resuelve |
|---|---|---|
| La mesa es en **primera persona**: no hay cursor, se apunta girando la cámara | Los clics por coordenadas no sirven | Movimientos **relativos** del ratón y una **calibración** de cuánto girar para cada utensilio |
| La lista de ingredientes es **alfabética y solo muestra lo que llevas** | La fila de cada ingrediente cambia con el inventario | Ventana **Inventario**: la app ordena como el juego (sin tildes) y calcula cuántas veces pulsar S |
| Los ingredientes quedan en **sacos** cuya posición depende del orden de selección; los minerales (azufre, carbón...) van a **otro sitio** | Hay que saber qué saco es cuál | Objetivos `saco_1..3` y `otro_1..3` asignados según el orden de selección |
| Las **animaciones mueven la cámara** | Los giros calibrados dejan de apuntar bien | Tras cada acción se abre y cierra la lista (I + Esc): el juego recoloca la cámara en la vista inicial |
| Con algo en la mano la **I está desactivada** y Esc abre el **menú de pausa** | Un reinicio a ciegas rompe la partida | La app **lee unos píxeles** de la pantalla y solo pulsa Esc si la lista se abrió de verdad |
| Cada animación dura distinto | Si la app no espera, la siguiente tecla se pierde | Modo **Aprender tiempos**: la app pita tras cada acción, tú pulsas F8 cuando termina y mide los tiempos |
| La cocción cuenta **desde que baja el caldero** | Los retrasos de las teclas falsean el tiempo | La espera se mide desde la X, descontando lo que tardan las teclas intermedias |

## Cómo funciona

```
 Recetario (recetas.json)           Datos del jugador
 base, caldero, mortero,            inventario.json  (qué llevas)
 hervir, redoma...                  vistas.json      (calibración de la cámara)
        │                           tiempos.json     (esperas medidas)
        ▼                                  │
  alquimia.py  ── traduce la receta a pasos básicos, calcula filas de la lista,
        │         sacos, tiempos y reinicios de vista
        ▼
  motor.py     ── ejecuta en un hilo, cuenta atrás de 3 s, parada global con F12
        │
        ▼
  acciones.py  ── teclas y ratón relativo (pydirectinput), esperas interrumpibles,
                  comprobación de la lista en pantalla (GetPixel)
```

Una receta se escribe como en la guía del juego, y la app se encarga del resto:

```json
{ "nombre": "Decocción de caléndula",
  "pasos": [
    { "tipo": "base",    "liquido": "Agua" },
    { "tipo": "caldero", "ingredientes": [["Ortiga", 1]] },
    { "tipo": "hervir",  "vueltas": 2 },
    { "tipo": "mortero", "ingredientes": [["Caléndula", 2]] },
    { "tipo": "redoma" }
  ]}
```

Incluye **28 recetas**, tomadas de la
[guía de alquimia de Raider King](https://raiderking.com/kingdom-come-deliverance-2-alchemy-guide-all-potion-recipes/).

## Instalación y uso rápido

Requisitos: Windows, Python 3.11 o superior, el juego a 2560×1440 y en ventana sin bordes
(recomendado).

```powershell
py -m pip install -r requirements.txt
```

1. Abre la app con doble clic en **`Alquimista.pyw`**, o con `py main.py` si quieres ver la consola.
2. **☰ Inventario**: marca lo que llevas.
3. **⌖ Calibrar vista**: apunta a cada utensilio con las flechas y guárdalo con **Fin**.
4. **⏱ Tiempos** o **Aprender tiempos**: ajusta las esperas.
5. Prueba primero en **Modo simulación**. Después entra en la mesa de alquimia, desmarca la
   simulación, pulsa **Iniciar** y vuelve al juego durante la cuenta atrás.

La guía completa está en **[docs/GUIA.md](docs/GUIA.md)**: calibración, aprendizaje de
tiempos, formato de `recetas.json` y referencia de todos los pasos.

## Estado del proyecto

**Confirmado en el juego**
- Selección de ingredientes con I / S / E / X
- Verter la base, coger de los sacos y echar al caldero
- Hervir con X y fuego potente con Q
- Reinicio de la cámara con I + Esc
- Llenar el frasco manteniendo E, y el alambique

**Pendiente de confirmar**
- «Verter y moler» en el mortero: ¿mantener E o una pulsación? Ahora se mantiene E 2 s.
- La calibración del **plato** del mortero (objetivo nuevo).
- El orden de los objetivos `otro_1..3` para los minerales.
- Las pólvoras (paso final «verter en el mortero y moler»).
- Los nombres secos de algunas hierbas que no salían en las capturas.

Historial de versiones en el **[CHANGELOG](CHANGELOG.md)**.

## Ramas y versionado

| Rama | Para qué |
|---|---|
| `main` | Versiones estables, etiquetadas (`v0.1.0`, `v0.2.0`...) |
| `test` | Lo que se está probando en el juego antes de pasar a `main` |
| `develop` | Integración del trabajo en curso |
| `feature/*`, `fix/*` | Un cambio concreto; sale de `develop` y vuelve a ella con un pull request |

Flujo: `feature/*` → `develop` → `test` (prueba en el juego) → `main` + etiqueta.
Las versiones siguen [SemVer](https://semver.org/lang/es/). Mientras sea `0.x`, puede
cambiar el formato de `recetas.json`.

## Estructura

```
Alquimista.pyw      lanzador sin consola
main.py             arranque
ui.py               ventana (tema pergamino), inventario, calibración y tiempos
motor.py            carga, valida y ejecuta recetas; parada con F12; aprendizaje de tiempos
alquimia.py         traduce recetas a pasos básicos
acciones.py         teclas, ratón relativo, esperas, lectura de pantalla
calibracion.py      giro de cámara con el teclado para calibrar
recetas.json        recetas, teclas, tiempos por defecto y procedimientos
docs/GUIA.md        guía de uso y referencia
```

`inventario.json`, `vistas.json` y `tiempos.json` son de cada jugador: la app los crea en
local y no se suben al repositorio.

## Aviso

Proyecto personal, sin relación con Warhorse Studios ni con Deep Silver. Está pensado para un
juego de un solo jugador: automatiza la entrada de teclado y ratón, no modifica el juego ni
sus archivos.
