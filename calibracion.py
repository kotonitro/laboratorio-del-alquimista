"""Calibración de vistas: la app gira la cámara del juego con el teclado
y apunta cuánto se ha movido. Así sabe luego hacia dónde mirar para cada
utensilio (caldero, mortero, sacos...).

Las teclas se pueden cambiar en recetas.json ("teclas_calibracion").
Por defecto (válidas en teclados 75%):
  Flechas          girar la vista
  Re Pág / Av Pág  paso más grande / más pequeño
  Inicio           fijar aquí la vista inicial (origen)
  Fin              guardar la vista actual en el objetivo seleccionado
  F9               ir al objetivo seleccionado (para comprobarlo)
  F10              volver a la vista inicial
  F7 / F8          objetivo anterior / siguiente
"""

import threading
from typing import Callable

from acciones import mover_relativo

PASOS = [2, 5, 10, 20, 40, 80, 160]

# Códigos de exploración (scan codes) de Windows. Se usan en lugar de los
# nombres porque Windows traduce los nombres al idioma del teclado.
# (código, es_teclado_numérico)
CODIGOS = {
    "flecha_arriba": (72, False), "flecha_abajo": (80, False),
    "flecha_izquierda": (75, False), "flecha_derecha": (77, False),
    "re_pag": (73, False), "av_pag": (81, False),
    "inicio": (71, False), "fin": (79, False),
    "insert": (82, False), "supr": (83, False),
    **{f"f{i}": (58 + i, False) for i in range(1, 11)},
    "f11": (87, False), "f12": (88, False),
    "num_8": (72, True), "num_2": (80, True), "num_4": (75, True), "num_6": (77, True),
    "num_0": (82, True), "num_5": (76, True), "num_1": (79, True), "num_3": (81, True),
    "num_mas": (78, True), "num_menos": (74, True),
}

TECLAS_DEFECTO = {
    "arriba": "flecha_arriba",
    "abajo": "flecha_abajo",
    "izquierda": "flecha_izquierda",
    "derecha": "flecha_derecha",
    "paso_mas": "re_pag",
    "paso_menos": "av_pag",
    "origen": "inicio",
    "guardar": "fin",
    "ir_objetivo": "f9",
    "volver_origen": "f10",
    "objetivo_anterior": "f7",
    "objetivo_siguiente": "f8",
}

# Nombres legibles para mostrar en la ventana
NOMBRES = {
    "flecha_arriba": "↑", "flecha_abajo": "↓", "flecha_izquierda": "←",
    "flecha_derecha": "→", "re_pag": "Re Pág", "av_pag": "Av Pág",
    "inicio": "Inicio", "fin": "Fin", "insert": "Insert", "supr": "Supr",
}


def nombre_tecla(clave: str) -> str:
    return NOMBRES.get(clave) or clave.upper().replace("NUM_", "Num ")


class Calibrador:
    def __init__(self, avisar: Callable[[str, object], None], teclas: dict | None = None):
        # avisar(evento, dato): "offset", "paso", "guardar", "log"
        self.avisar = avisar
        self.teclas = {**TECLAS_DEFECTO, **(teclas or {})}
        self.offset = [0, 0]
        self.i_paso = 4
        self.objetivo: list | None = None   # [dx, dy] del objetivo seleccionado
        self._gancho = None
        self._lock = threading.Lock()
        # (scan_code, es_numerico) -> acción
        self._mapa = {}
        for accion, tecla in self.teclas.items():
            if tecla not in CODIGOS:
                raise ValueError(f"Tecla de calibración desconocida: '{tecla}'. "
                                 f"Válidas: {', '.join(CODIGOS)}")
            self._mapa[CODIGOS[tecla]] = accion

    @property
    def paso(self) -> int:
        return PASOS[self.i_paso]

    def ayuda(self) -> dict:
        """{"arriba": "↑", ...} para mostrar en la ventana."""
        return {a: nombre_tecla(t) for a, t in self.teclas.items()}

    def activar(self) -> bool:
        try:
            import keyboard
            self._gancho = keyboard.on_press(self._tecla)
            return True
        except Exception as e:
            self.avisar("log", f"⚠ No se pudo activar el teclado: {e}")
            return False

    def desactivar(self):
        if self._gancho is not None:
            import keyboard
            keyboard.unhook(self._gancho)
            self._gancho = None

    def _mover(self, dx, dy):
        with self._lock:
            try:
                mover_relativo(dx, dy)
            except Exception as e:
                self.avisar("log", f"✖ {e}")
                return
            self.offset[0] += dx
            self.offset[1] += dy
        self.avisar("offset", tuple(self.offset))

    def _tecla(self, ev):
        accion = self._mapa.get((ev.scan_code, bool(getattr(ev, "is_keypad", False))))
        if accion is None:
            return
        p = self.paso
        if accion == "arriba":
            self._mover(0, -p)
        elif accion == "abajo":
            self._mover(0, p)
        elif accion == "izquierda":
            self._mover(-p, 0)
        elif accion == "derecha":
            self._mover(p, 0)
        elif accion == "paso_mas":
            self.i_paso = min(len(PASOS) - 1, self.i_paso + 1)
            self.avisar("paso", self.paso)
        elif accion == "paso_menos":
            self.i_paso = max(0, self.i_paso - 1)
            self.avisar("paso", self.paso)
        elif accion == "origen":
            self.offset = [0, 0]
            self.avisar("offset", (0, 0))
            self.avisar("log", "Vista inicial fijada (0, 0)")
        elif accion == "guardar":
            self.avisar("guardar", tuple(self.offset))
        elif accion == "ir_objetivo" and self.objetivo is not None:
            self._mover(self.objetivo[0] - self.offset[0], self.objetivo[1] - self.offset[1])
        elif accion == "objetivo_anterior":
            self.avisar("objetivo", -1)
        elif accion == "objetivo_siguiente":
            self.avisar("objetivo", +1)
        elif accion == "volver_origen":
            self._mover(-self.offset[0], -self.offset[1])
