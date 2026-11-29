# Changelog

Todos los cambios importantes del proyecto. Formato basado en
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado
[SemVer](https://semver.org/lang/es/).

## [Sin publicar]

## [0.1.0] - 2026-11-29

Primera versión, en pruebas en el juego.

### Añadido
- Interfaz tkinter con tema pergamino: recetario, ficha de la poción, Diario, simulación,
  cuenta atrás de 3 s y parada global con F12.
- Motor de recetas en un hilo, con pasos básicos (tecla, mantener, mirar, mover, clic,
  arrastre, repetir, espera) y pasos de alquimia (base, caldero, mortero, hervir, destilar,
  redoma).
- 28 recetas de la guía de alquimia de Raider King.
- Ventana **Inventario**: calcula la fila de cada ingrediente en la lista alfabética del juego.
- **Calibración de vista** con teclado (flechas, Inicio, Fin, F7–F10), pensada para teclados 75%.
- Sacos (`saco_1..3`) y sitio aparte para minerales (`otro_1..3`).
- Ventana **Tiempos** y modo **Aprender tiempos** (pitido + F8).
- Reinicio de la cámara tras cada acción (I + Esc), comprobando en pantalla que la lista se
  abrió para no abrir el menú de pausa.
- Cocción medida desde que baja el caldero.
- Lanzador `Alquimista.pyw` sin consola, que guarda los errores en `error.log`.

[Sin publicar]: https://github.com/kotonitro/laboratorio-del-alquimista/compare/v0.1.0...develop
[0.1.0]: https://github.com/kotonitro/laboratorio-del-alquimista/releases/tag/v0.1.0
