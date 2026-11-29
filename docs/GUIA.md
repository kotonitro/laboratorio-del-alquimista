# Guía de uso y referencia

Automatizador de pociones para *Kingdom Come: Deliverance II* (Windows, Python 3.11+).
Eliges una receta, pulsas **Iniciar** y la aplicación hace la poción en la mesa de
alquimia: elige los ingredientes, apunta la vista a cada utensilio y pulsa las teclas.
**F12** la detiene en cualquier momento, aunque el juego tenga el foco.

## Instalación

```powershell
py -m pip install pydirectinput keyboard
```

## Ejecución

Doble clic en **`Alquimista.pyw`** (sin ventana de consola). Si falla al arrancar,
muestra el error y lo guarda en `error.log`. Para depurar: `py main.py`.

Si F12 o las teclas de calibración no responden con el juego delante, abre la app como
administrador.

## Preparación (una sola vez)

### 1. Inventario

Botón **☰ Inventario**. Marca todo lo que aparece en la lista «¿Qué ingredientes voy a
usar en la pócima?», aunque no lo vayas a usar. La lista del juego va en orden
alfabético y solo muestra lo que llevas, así que la app calcula con esto cuántas veces
pulsar **S** para llegar a cada ingrediente. A la derecha ves el orden calculado:
compáralo con el juego. Si en el juego sale algo que no está, añádelo con
«+ Añadir otro». Vuelve a abrirlo cuando se te acabe o consigas un ingrediente.

### 2. Calibrar vista

La mesa es en primera persona: para usar el caldero, el mortero, etc. hay que mirarlo.
La app gira la cámara con movimientos del ratón y necesita saber cuánto girar para cada
utensilio. Botón **⌖ Calibrar vista**, y con el juego delante:

1. Entra en la mesa, pulsa **I**, elige un ingrediente y confirma con **X**. No toques el ratón.
2. **Inicio**: fija esta como vista inicial.
3. El objetivo marcado en la lista (caldero, mortero, frasco, vino, saco_1...) es el que
   se guarda; **F7 / F8** lo cambia sin salir del juego. Gira con las **flechas** hasta
   que el juego muestre su etiqueta y pulsa **Fin** para guardarlo (pasa solo al
   siguiente). **Re Pág / Av Pág** cambia el tamaño del paso.
4. **F9** va al objetivo marcado y **F10** vuelve a la vista inicial, para comprobar.

Las teclas se pueden cambiar en `recetas.json` con una sección `teclas_calibracion`, por
ejemplo `"teclas_calibracion": {"guardar": "supr", "origen": "f6"}`. Acciones: `arriba`,
`abajo`, `izquierda`, `derecha`, `paso_mas`, `paso_menos`, `origen`, `guardar`,
`ir_objetivo`, `volver_origen`, `objetivo_anterior`, `objetivo_siguiente`. Teclas
válidas: `flecha_arriba`, `flecha_abajo`, `flecha_izquierda`, `flecha_derecha`,
`re_pag`, `av_pag`, `inicio`, `fin`, `insert`, `supr`, `f1`…`f12` y las del teclado
numérico (`num_0`, `num_8`...).

`saco_1`, `saco_2` y `saco_3` son los sacos de las plantas: `saco_1` es el del ingrediente
que va más arriba en la lista (lo dice su etiqueta), `saco_2` el segundo y `saco_3` el
tercero; en la mesa quedan de derecha a izquierda. Para calibrarlos, selecciona 3 plantas.
Si algún día resulta al revés, `config.orden_sacos` = `"inverso"` da la vuelta al orden. Se guarda en `vistas.json`.

Lo que no es planta (Azufre, Carbón, Carbón lixiviado, Salitre, Colmillo de jabalí,
Telaraña) no va a los sacos sino a otro sitio de la mesa: `otro_1`, `otro_2`, `otro_3`,
con la misma regla y numerados aparte. Se marca en `recetas.json` con
`"lugar": "otro"` en el ingrediente. Si cambias la
sensibilidad del ratón del juego, hay que recalibrar.

### 3. Tiempos: modo «Aprender tiempos» (recomendado)

No hace falta calcular nada:

1. Marca **Aprender tiempos** (desmarca solo la simulación), elige una receta corta,
   pulsa Iniciar y cambia al juego.
2. La app hace la poción. Tras cada acción (verter, coger, echar, bajar el caldero...)
   suena un pitido corto y se queda esperando: mira el juego y pulsa **F8** cuando
   termine la animación.
3. Al acabar, guarda lo medido con un margen (+25 % y +300 ms) en `tiempos.json` y
   desmarca la casilla. Desde ahí las recetas van solas.

Si paras con F12 a mitad, se guarda lo que ya se midió. Las pulsaciones de F8 antes del
pitido se ignoran. La tecla se cambia en `recetas.json` con `"tecla_listo"` dentro de
`config`. Hervir no se mide: siempre son 10 s por vuelta.

### Ajuste manual de tiempos

Botón **⏱ Tiempos**. Es lo que espera la app después de cada acción (verter, coger,
echar al caldero, moler, bajar/subir el caldero...) para que el juego termine la
animación. Si una acción se pierde o se adelanta, súbele el tiempo a esa acción.
«Multiplicar todo ×» alarga o acorta todas a la vez (×1.5 = un 50% más), salvo el
tiempo de hervir, que va por vueltas. Se guarda en `tiempos.json`; los
valores por defecto están en `config.esperas` de `recetas.json`.

## Cómo probar

1. **Simulación**: deja marcado «Modo simulación» y pulsa Iniciar. El Diario muestra
   cada acción. Las marcadas con ✎ están sin confirmar.
2. **Teclas reales sin el juego**: receta «Prueba en el Bloc de notas».
3. **Con el juego**: entra en la mesa de alquimia (sin abrir la lista), desmarca la
   simulación, pulsa Iniciar y cambia al juego durante la cuenta atrás. Ten el dedo en F12.

## Cómo funciona una receta

Ya dentro de la mesa, la app ejecuta en este orden: **I** abre la lista de ingredientes →
bajar con S y seleccionar con E cada ingrediente → confirmar con X → pasos de la receta →
esperar el cartel y volver a la vista inicial (sin salir de la mesa, lista para la
siguiente tanda).

```json
{ "nombre": "Schnapps salvador", "descripcion": "Texto libre", "repeticiones": 1,
  "pasos": [
    { "tipo": "base", "liquido": "Vino" },
    { "tipo": "caldero", "ingredientes": [["Ortiga", 1]] },
    { "tipo": "hervir", "vueltas": 2 },
    { "tipo": "mortero", "ingredientes": [["Belladona", 2]] },
    { "tipo": "hervir", "vueltas": 1, "fuelle": true },
    { "tipo": "redoma" }
  ]}
```

| tipo          | campos                         | qué hace                                              |
|---------------|--------------------------------|-------------------------------------------------------|
| `base`        | `liquido`                      | mira el recipiente del líquido y pulsa E              |
| `caldero`     | `ingredientes` `[[nombre, n]]` | coge del saco (E), mira el caldero, E                 |
| `mortero`     | `ingredientes` `[[nombre, n]]` | coge del saco y E en el **plato** del mortero (por cada unidad); en el mortero, **mantener E** («Verter y moler») y esperar; con el mortero en la mano, mira el caldero y E |
| `hervir`      | `vueltas`, `fuelle` (opc.)     | X baja el caldero (Q si es fuego potente), espera 10 s por vuelta contados desde la X y X lo sube |
| `destilar`    | —                              | E en el frasco, animación, E en el alambique          |
| `redoma`      | —                              | E en el frasco, animación, **mantener E** en el caldero |
| `moler_final` | —                              | pólvoras (sin confirmar)                              |

### Reinicio de la vista

Algunas animaciones del juego mueven la cámara, y entonces los giros calibrados dejan de
apuntar bien. Por eso, tras cada acción principal (verter, echar, moler, hervir,
destilar...) la app ejecuta el procedimiento `reiniciar_vista` de `recetas.json`
(abrir y cerrar I, confirmado: el juego recoloca la cámara) y da la vista por reiniciada en la posición inicial.
Antes de pulsar Esc, la app **mira la pantalla** para comprobar que la lista de
ingredientes de verdad se abrió (busca su cabecera y su pie rojos). Si no se abrió,
reintenta con I y, si sigue sin abrirse, no pulsa Esc, porque abriría el menú de pausa.
Lo mismo al principio de la receta. En pantalla completa exclusiva la pantalla no se
puede leer y la app sigue a ciegas: usa el modo sin bordes si puedes.
Se activa o desactiva con `config.reiniciar_vista` y la lista de acciones está en
`config.reiniciar_tras`.

`"manual": true` en una receta la ejecuta tal cual, sin abrir la lista (pruebas).

## `recetas.json`

- `config`: `ms_por_vuelta` (10000 = 10 s por vuelta), `esperas` (tiempos por defecto),
  `reiniciar_vista` y `reiniciar_tras`.
- `teclas`: alias. Confirmadas: `inventario` = I, `seleccionar`/`accion` = E, `lista_abajo` = S,
  `confirmar`/`caldero` = X, `fuelle` = Q, `salir` = Esc.
- `bases`: qué objetivo de vista corresponde a cada líquido.
- `ingredientes`: nombre en la receta → nombre en la lista del juego (`juego`). Si el
  juego lo llama distinto, corrígelo aquí: el orden alfabético depende de ese nombre.
- `objetivos`: los objetivos que aparecen en la calibración.
- `procedimientos`: cómo se hace cada acción, con pasos básicos. Se corrige aquí una vez
  y vale para todas las pociones. Los pasos con `"todo": true` están sin confirmar.
- `recetas`: las pociones (28, de la guía de alquimia de Raider King).

Pulsa **Recargar** tras editar el JSON.

### Pasos básicos

| tipo           | campos                                    | qué hace                                   |
|----------------|-------------------------------------------|--------------------------------------------|
| `tecla`        | `valor`                                   | pulsa una tecla (`"$alias"` usa `teclas`)  |
| `mantener`     | `valor`, `ms`                             | mantiene la tecla                          |
| `mirar`        | `objetivo`, `ms` (opc.)                   | gira la vista a un objetivo calibrado      |
| `mover`        | `dx`, `dy`, `boton`, `rastrear` (opc.)    | mueve el ratón en relativo (con clic si `boton`) |
| `clic`         | `x`, `y`                                  | clic en una posición de pantalla           |
| `arrastre`     | `x1`, `y1`, `x2`, `y2`, `duracion_ms`     | arrastre con cursor visible                |
| `repetir`      | `veces`, `pasos`                          | repite un bloque                           |
| `espera`       | `ms`                                      | pausa                                      |
| `origen_vista` | —                                         | la vista actual pasa a ser (0, 0)          |
| `abrir_lista`  | `ms` (opc.)                               | pulsa I y comprueba en pantalla que la lista se abrió |
| `reinicio_vista` | `ms` (opc.)                             | abre y cierra la lista (solo pulsa Esc si se abrió) y fija el origen |

Opcionales en cualquier paso: `nota` (texto en el Diario) y `todo`.

## Archivos

- `Alquimista.pyw` — lanzador sin consola. `main.py` — arranque.
- `ui.py` — ventana, inventario y calibración.
- `motor.py` — carga, valida y ejecuta recetas en un hilo; parada con F12.
- `alquimia.py` — traduce la receta a pasos básicos (selección, sacos, hervir...).
- `acciones.py` — pasos básicos (teclas, ratón relativo, esperas).
- `calibracion.py` — giro de cámara con el teclado (flechas, Inicio, Fin, F7–F10).
- `recetas.json` — recetas y configuración (en el repositorio).
- `inventario.json`, `vistas.json`, `tiempos.json` — datos personales de cada jugador; los crea la app y no se suben al repositorio.
