"""Motor: carga recetas, las valida y las ejecuta en un hilo aparte,
con parada de emergencia mediante una tecla global (F12 por defecto)."""

import json
import threading
from pathlib import Path
from typing import Callable

from acciones import ACCIONES, CAMPOS_REQUERIDOS, Contexto, Detenido, esperar_ms
from alquimia import ErrorReceta, Expansor

RUTA_RECETAS = Path(__file__).with_name("recetas.json")
RUTA_INVENTARIO = Path(__file__).with_name("inventario.json")
RUTA_VISTAS = Path(__file__).with_name("vistas.json")
RUTA_TIEMPOS = Path(__file__).with_name("tiempos.json")


# --- Carga y validación --------------------------------------------------

def _leer_json(ruta: Path, defecto):
    if not ruta.exists():
        return defecto
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def _escribir_json(ruta: Path, datos):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)


def cargar_recetas(ruta: Path = RUTA_RECETAS) -> dict:
    """Carga recetas.json y añade el inventario y las vistas calibradas
    (en "_inventario" y "_vistas")."""
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    for clave in ("teclas", "config", "procedimientos", "ingredientes", "bases"):
        datos.setdefault(clave, {})
    datos.setdefault("recetas", [])
    datos.setdefault("objetivos", [])
    datos["_inventario"] = _leer_json(RUTA_INVENTARIO, {}).get("tengo", [])
    datos["_vistas"] = _leer_json(RUTA_VISTAS, {})
    datos["_tiempos"] = _leer_json(RUTA_TIEMPOS, {})
    return datos


def guardar_tiempos(tiempos: dict):
    _escribir_json(RUTA_TIEMPOS, tiempos)


def guardar_inventario(tengo: list[str]):
    _escribir_json(RUTA_INVENTARIO, {"tengo": sorted(tengo)})


def guardar_vistas(vistas: dict):
    _escribir_json(RUTA_VISTAS, vistas)


def preparar(receta: dict, datos: dict) -> tuple[list, list[str]]:
    """Expande la receta completa y valida. Devuelve (pasos, errores)."""
    try:
        pasos = Expansor(datos, datos.get("_inventario")).receta_completa(receta)
    except ErrorReceta as e:
        return [], [str(e)]
    return pasos, validar_pasos(pasos)


def vistas_faltantes(pasos: list, vistas: dict) -> list[str]:
    """Objetivos usados por "mirar" que aún no están calibrados."""
    faltan = []
    for p in pasos:
        if p.get("tipo") == "mirar" and p.get("objetivo") not in vistas                 and p.get("objetivo") != "origen":
            if p["objetivo"] not in faltan:
                faltan.append(p["objetivo"])
        if p.get("tipo") == "repetir":
            for o in vistas_faltantes(p.get("pasos", []), vistas):
                if o not in faltan:
                    faltan.append(o)
    return faltan


def validar_pasos(pasos: list, ruta: str = "pasos") -> list[str]:
    """Devuelve una lista de errores (vacía si todo está bien)."""
    errores = []
    if not isinstance(pasos, list):
        return [f"{ruta}: debe ser una lista"]
    for i, paso in enumerate(pasos):
        donde = f"{ruta}[{i}]"
        tipo = paso.get("tipo") if isinstance(paso, dict) else None
        if tipo not in CAMPOS_REQUERIDOS:
            errores.append(f"{donde}: tipo desconocido {tipo!r}")
            continue
        for campo in CAMPOS_REQUERIDOS[tipo]:
            if campo not in paso:
                errores.append(f"{donde} ({tipo}): falta el campo '{campo}'")
        if tipo == "repetir" and "pasos" in paso:
            errores += validar_pasos(paso["pasos"], f"{donde}.pasos")
    return errores


def contar_todos(pasos: list) -> int:
    """Cuenta los pasos marcados con "todo" (pendientes de confirmar)."""
    n = 0
    for p in pasos:
        if p.get("todo"):
            n += 1
        if p.get("tipo") == "repetir":
            n += contar_todos(p.get("pasos", []))
    return n


# --- Ejecución -----------------------------------------------------------

class Motor:
    def __init__(self, log: Callable[[str], None], al_terminar: Callable[[str], None],
                 al_cuenta: Callable[[int], None] | None = None):
        self.log = log
        self.al_terminar = al_terminar      # recibe "ok", "detenido" o "error"
        self.al_cuenta = al_cuenta or (lambda n: None)
        self.parar_evento = threading.Event()
        self.hilo: threading.Thread | None = None
        self.tecla_parada: str | None = None

    @property
    def ocupado(self) -> bool:
        return self.hilo is not None and self.hilo.is_alive()

    # Parada de emergencia global -----------------------------------------
    def registrar_parada(self, tecla: str = "f12") -> bool:
        """Registra la tecla global. Funciona aunque el juego tenga el foco."""
        try:
            import keyboard
            keyboard.add_hotkey(tecla, self.parar, suppress=False)
            self.tecla_parada = tecla
            return True
        except Exception as e:  # ImportError o falta de permisos
            self.log(f"⚠ No se pudo registrar la tecla de parada '{tecla}': {e}")
            return False

    def liberar_parada(self):
        if self.tecla_parada:
            try:
                import keyboard
                keyboard.remove_hotkey(self.tecla_parada)
            except Exception:
                pass

    def parar(self):
        if self.ocupado and not self.parar_evento.is_set():
            self.log("■ Parada solicitada")
        self.parar_evento.set()

    # Ejecución -----------------------------------------------------------
    def iniciar(self, receta: dict, datos: dict, simulacion: bool,
                cuenta_atras: int = 3, aprender: bool = False) -> bool:
        if self.ocupado:
            return False
        pasos, errores = preparar(receta, datos)
        if errores:
            self.log("✖ La receta tiene errores:")
            for e in errores:
                self.log("   " + e)
            return False
        vistas = datos.get("_vistas", {})
        faltan = vistas_faltantes(pasos, vistas)
        if faltan and not simulacion:
            self.log("✖ Faltan vistas por calibrar: " + ", ".join(faltan))
            return False

        teclas = {**datos.get("teclas", {}), **receta.get("teclas", {})}
        receta = {**receta, "pasos": pasos}  # se ejecuta la versión expandida
        self.parar_evento.clear()
        ctx = Contexto(simulacion=simulacion, parar=self.parar_evento,
                       log=self.log, teclas=teclas, vistas=vistas, aprender=aprender,
                       tecla_listo=datos.get("config", {}).get("tecla_listo", "f8"))
        if aprender:
            # Una sola tanda: basta para medir cada acción.
            receta = {**receta, "repeticiones": 1}
            try:
                import keyboard
                self._gancho_listo = keyboard.add_hotkey(ctx.tecla_listo, ctx.listo.set)
            except Exception as e:
                self.log(f"✖ No se pudo registrar la tecla {ctx.tecla_listo.upper()}: {e}")
                return False
        self.hilo = threading.Thread(target=self._ejecutar,
                                     args=(receta, ctx, cuenta_atras), daemon=True)
        self.hilo.start()
        return True

    def _guardar_aprendido(self, ctx: Contexto):
        """Guarda lo medido (+25% y +300 ms de margen) en tiempos.json."""
        if not ctx.medidos:
            return
        tiempos = _leer_json(RUTA_TIEMPOS, {})
        esperas = tiempos.setdefault("esperas", {})
        factor = float(tiempos.get("factor", 1.0)) or 1.0
        self.log("⏱ Tiempos aprendidos (con margen):")
        for clave, valores in ctx.medidos.items():
            ms = int(round((max(valores) * 1.25 + 300) / 50) * 50)
            # Se guarda dividido por el factor para que, al multiplicar, quede igual.
            esperas[clave] = int(ms / factor)
            self.log(f"   {clave}: {ms} ms")
        guardar_tiempos(tiempos)
        self.log("Guardados en tiempos.json. Desmarca «Aprender tiempos» y prueba la receta.")

    def _ejecutar(self, receta: dict, ctx: Contexto, cuenta_atras: int):
        modo = "SIMULACIÓN" if ctx.simulacion else "JUEGO"
        if ctx.aprender:
            modo += " · APRENDIENDO TIEMPOS"
        resultado = "ok"
        try:
            # Cuenta regresiva para cambiar el foco a la ventana del juego.
            for n in range(cuenta_atras, 0, -1):
                self.al_cuenta(n)
                self.log(f"Comienza en {n}…")
                esperar_ms(1000, ctx)
            self.al_cuenta(0)

            self.log(f"▶ [{modo}] {receta.get('nombre', 'Receta')}")
            veces = int(receta.get("repeticiones", 1))
            for i in range(veces):
                if veces > 1:
                    self.log(f"— Tanda {i + 1}/{veces} —")
                self._ejecutar_pasos(receta["pasos"], ctx, nivel=0)
            self.log("✔ Receta terminada")
        except Detenido:
            resultado = "detenido"
            self.log("■ Receta detenida")
        except Exception as e:
            resultado = "error"
            self.log(f"✖ Error: {e}")
        finally:
            if ctx.aprender:
                try:
                    import keyboard
                    keyboard.remove_hotkey(self._gancho_listo)
                except Exception:
                    pass
                self._guardar_aprendido(ctx)  # también si se paró a medias
            self.al_cuenta(0)
            self.al_terminar(resultado)

    def _ejecutar_pasos(self, pasos: list, ctx: Contexto, nivel: int):
        sangria = "  " * nivel
        for paso in pasos:
            if ctx.parar.is_set():
                raise Detenido()
            # "nota" es solo descriptiva; se muestra en el registro.
            if "nota" in paso:
                ctx.log(f"{sangria}· {paso['nota']}")
            tipo = paso["tipo"]
            if tipo == "repetir":
                for i in range(int(paso["veces"])):
                    ctx.log(f"{sangria}↻ Repetición {i + 1}/{paso['veces']}")
                    self._ejecutar_pasos(paso["pasos"], ctx, nivel + 1)
            else:
                # Envolvemos el log para sangrar los pasos anidados y
                # marcar con ✎ los pasos sin confirmar (TODO).
                log_original = ctx.log
                marca = "✎ " if paso.get("todo") else "  "
                ctx.log = lambda m, s=sangria + marca: log_original(f"{s}{m}")
                try:
                    ACCIONES[tipo](paso, ctx)
                finally:
                    ctx.log = log_original
