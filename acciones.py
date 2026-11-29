"""Implementación de cada tipo de paso de una receta.

Cada acción recibe el paso (dict) y un contexto (Contexto) con:
  - simulacion: si es True solo se registra el paso, no se envía nada al juego.
  - parar: threading.Event que se activa con la parada de emergencia.
  - log: función para escribir mensajes en la interfaz.
"""

import threading
import time
from dataclasses import dataclass, field
from typing import Callable

# Granularidad de las esperas: cada cuánto se revisa si hay que parar.
INTERVALO_CHEQUEO_S = 0.02


class Detenido(Exception):
    """Se lanza cuando el usuario pide parar a mitad de una receta."""


@dataclass
class Contexto:
    simulacion: bool
    parar: threading.Event
    log: Callable[[str], None]
    # Alias de teclas ("$confirmar" -> "enter"), ver recetas.json.
    teclas: dict = field(default_factory=dict)
    # Vistas calibradas: {"caldero": [dx, dy], ...} desde la vista inicial.
    vistas: dict = field(default_factory=dict)
    # Desplazamiento actual de la cámara respecto a la vista inicial.
    offset: list = field(default_factory=lambda: [0, 0])
    # Modo aprendizaje: en vez de esperar, se mide cuánto tarda el usuario
    # en pulsar la tecla de "listo" tras cada acción.
    aprender: bool = False
    listo: threading.Event = field(default_factory=threading.Event)
    tecla_listo: str = "f8"
    medidos: dict = field(default_factory=dict)
    # Instante marcado por una tecla con "marcar": true (inicio de la cocción).
    marca: float | None = None


# --- Acceso perezoso a pydirectinput -------------------------------------
# Se importa solo al usarlo, así el modo simulación funciona sin instalarlo.
_pdi = None


def _entrada():
    global _pdi
    if _pdi is None:
        import pydirectinput

        # Desactivamos el "failsafe" de esquina: en juegos el ratón suele
        # quedar fijo en el centro. La parada de emergencia es F12.
        pydirectinput.FAILSAFE = False
        # Pausa mínima entre llamadas de pydirectinput.
        pydirectinput.PAUSE = 0.02
        _pdi = pydirectinput
    return _pdi


# --- Utilidades ----------------------------------------------------------

def comprobar_parada(ctx: Contexto):
    if ctx.parar.is_set():
        raise Detenido()


def esperar_ms(ms: float, ctx: Contexto):
    """Espera interrumpible: revisa la parada cada pocos milisegundos."""
    fin = time.perf_counter() + ms / 1000.0
    while True:
        comprobar_parada(ctx)
        restante = fin - time.perf_counter()
        if restante <= 0:
            return
        time.sleep(min(INTERVALO_CHEQUEO_S, restante))


def resolver_tecla(valor: str, ctx: Contexto) -> str:
    """Traduce "$alias" usando la tabla de teclas de la receta."""
    if isinstance(valor, str) and valor.startswith("$"):
        alias = valor[1:]
        if alias not in ctx.teclas:
            raise ValueError(f"Alias de tecla desconocido: {valor}")
        return ctx.teclas[alias]
    return valor


# --- Acciones ------------------------------------------------------------

def accion_tecla(paso: dict, ctx: Contexto):
    tecla = resolver_tecla(paso["valor"], ctx)
    ctx.log(f"Tecla: {tecla}")
    if paso.get("marcar"):
        ctx.marca = time.perf_counter()
    if not ctx.simulacion:
        _entrada().press(tecla)


def accion_mantener(paso: dict, ctx: Contexto):
    tecla = resolver_tecla(paso["valor"], ctx)
    ms = paso["ms"]
    ctx.log(f"Mantener: {tecla} durante {ms} ms")
    if ctx.simulacion:
        esperar_ms(ms, ctx)
        return
    pdi = _entrada()
    pdi.keyDown(tecla)
    try:
        esperar_ms(ms, ctx)
    finally:
        # Siempre soltamos la tecla, aunque se haya pulsado F12.
        pdi.keyUp(tecla)


def accion_clic(paso: dict, ctx: Contexto):
    x, y = paso["x"], paso["y"]
    ctx.log(f"Clic en ({x}, {y})")
    if not ctx.simulacion:
        pdi = _entrada()
        pdi.moveTo(x, y)
        pdi.click()


def accion_arrastre(paso: dict, ctx: Contexto):
    x1, y1, x2, y2 = paso["x1"], paso["y1"], paso["x2"], paso["y2"]
    duracion = paso.get("duracion_ms", 300)
    ctx.log(f"Arrastre ({x1}, {y1}) -> ({x2}, {y2}) en {duracion} ms")
    if ctx.simulacion:
        esperar_ms(duracion, ctx)
        return

    pdi = _entrada()
    pdi.moveTo(x1, y1)
    pdi.mouseDown()
    pausa_original = pdi.PAUSE
    pdi.PAUSE = 0  # controlamos nosotros el ritmo del movimiento
    try:
        # Interpolamos a mano en pasos de ~10 ms para un movimiento continuo
        # (algunos juegos ignoran saltos bruscos del cursor).
        n = max(1, int(duracion / 10))
        for i in range(1, n + 1):
            comprobar_parada(ctx)
            t = i / n
            pdi.moveTo(round(x1 + (x2 - x1) * t), round(y1 + (y2 - y1) * t))
            time.sleep(duracion / 1000.0 / n)
    finally:
        pdi.PAUSE = pausa_original
        pdi.mouseUp()


# --- Movimiento de cámara (primera persona) -------------------------------
# El juego no usa un cursor: la vista gira con movimientos RELATIVOS del
# ratón. Los movimientos grandes se trocean para que el juego no los recorte.
TROZO_PX = 25
PAUSA_TROZO_S = 0.006


def mover_relativo(dx: int, dy: int, parar: threading.Event | None = None,
                   boton: bool = False, duracion_ms: int | None = None):
    """Mueve la vista (dx, dy) en trozos. Compartido con la calibración.
    Con duracion_ms el movimiento se reparte en ese tiempo (p. ej. moler)."""
    pdi = _entrada()
    pausa_original = pdi.PAUSE
    pdi.PAUSE = 0
    if boton:
        pdi.mouseDown()
    try:
        n = max(1, int(max(abs(dx), abs(dy)) / TROZO_PX))
        pausa = PAUSA_TROZO_S if not duracion_ms else duracion_ms / 1000.0 / n
        hechos_x = hechos_y = 0
        for i in range(1, n + 1):
            if parar is not None and parar.is_set():
                raise Detenido()
            # Repartimos sin errores de redondeo acumulados.
            sx, sy = round(dx * i / n) - hechos_x, round(dy * i / n) - hechos_y
            hechos_x += sx
            hechos_y += sy
            if sx or sy:
                pdi.moveRel(sx, sy, relative=True)
            time.sleep(pausa)
    finally:
        if boton:
            pdi.mouseUp()
        pdi.PAUSE = pausa_original


def accion_mover(paso: dict, ctx: Contexto):
    """Mueve el ratón en relativo. "boton": true lo hace con clic izquierdo
    pulsado; "rastrear": false no cuenta el movimiento como giro de cámara
    (p. ej. al moler, si el ratón mueve la mano y no la vista)."""
    dx, dy = int(paso["dx"]), int(paso["dy"])
    boton = bool(paso.get("boton", False))
    duracion = paso.get("duracion_ms")
    ctx.log(f"Mover ratón ({dx:+}, {dy:+})" + (" con clic" if boton else "")
            + (f" en {duracion} ms" if duracion else ""))
    if ctx.simulacion:
        if duracion:
            esperar_ms(int(duracion), ctx)
    else:
        mover_relativo(dx, dy, ctx.parar, boton, int(duracion) if duracion else None)
    if paso.get("rastrear", True):
        ctx.offset[0] += dx
        ctx.offset[1] += dy


def accion_mirar(paso: dict, ctx: Contexto):
    """Gira la vista hacia un objetivo calibrado (caldero, saco_1, ...)."""
    nombre = paso["objetivo"]
    if nombre == "origen":  # vista inicial, siempre conocida
        tx, ty = 0, 0
    elif nombre not in ctx.vistas:
        if ctx.simulacion:
            ctx.log(f"Mirar: {nombre}  (⚠ sin calibrar)")
            return
        raise ValueError(f"La vista '{nombre}' no está calibrada (botón Calibrar vista)")
    else:
        tx, ty = ctx.vistas[nombre]
    dx, dy = tx - ctx.offset[0], ty - ctx.offset[1]
    ctx.log(f"Mirar: {nombre}  ({dx:+}, {dy:+})")
    if not ctx.simulacion:
        mover_relativo(dx, dy, ctx.parar)
    ctx.offset[0], ctx.offset[1] = tx, ty
    esperar_ms(int(paso.get("ms", 250)), ctx)  # que el juego muestre la etiqueta


# --- Detección de la lista de ingredientes en pantalla -------------------
# La lista «¿Qué ingredientes voy a usar...?» tiene una cabecera y un pie
# rojos. Se miran unos pocos píxeles (posiciones medidas a 2560x1440 y
# escaladas a la pantalla real). Sin dependencias: GetPixel de Windows.
PUNTOS_LISTA = [(300, 230), (500, 260), (700, 290), (900, 250), (400, 320),
                (200, 1250), (600, 1250), (1000, 1250)]
MINIMO_ROJOS = 5


def lista_abierta() -> bool | None:
    """True si la lista está en pantalla, False si no, None si no se puede
    leer la pantalla (p. ej. pantalla completa exclusiva: todo sale negro)."""
    try:
        import ctypes
        user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
        ancho, alto = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        dc = user32.GetDC(0)
        try:
            colores = []
            for x, y in PUNTOS_LISTA:
                c = gdi32.GetPixel(dc, int(x * ancho / 2560), int(y * alto / 1440))
                colores.append((c & 0xFF, (c >> 8) & 0xFF, (c >> 16) & 0xFF))
        finally:
            user32.ReleaseDC(0, dc)
    except Exception:
        return None
    if all(sum(c) < 20 for c in colores):
        return None
    rojos = sum(1 for r, g, b in colores if r >= 50 and r > 2 * g and r > 2 * b)
    return rojos >= MINIMO_ROJOS


def _abrir_lista(paso: dict, ctx: Contexto, intentos: int = 3) -> bool | None:
    """Pulsa I hasta que la lista aparezca. Devuelve True (abierta),
    False (no se abrió) o None (no se puede comprobar la pantalla)."""
    tecla = resolver_tecla("$inventario", ctx)
    ms = int(paso.get("ms", 1500))
    for intento in range(1, intentos + 1):
        ctx.log(f"Tecla: {tecla}" + (f"  (intento {intento})" if intento > 1 else ""))
        if ctx.simulacion:
            esperar_ms(ms, ctx)
            return True
        _entrada().press(tecla)
        esperar_ms(ms, ctx)
        estado = lista_abierta()
        if estado is None or estado:
            return estado
        ctx.log("  La lista no se abrió todavía; espero y reintento")
        esperar_ms(1000, ctx)
    return False


def accion_abrir_lista(paso: dict, ctx: Contexto):
    """Abre la lista de ingredientes (I) comprobando que de verdad se abrió."""
    estado = _abrir_lista(paso, ctx)
    if estado is False:
        raise ValueError("La lista de ingredientes no se abrió al pulsar I. "
                         "¿Estás dentro de la mesa de alquimia?")
    if estado is None:
        ctx.log("  (no se puede leer la pantalla; sigo sin comprobar)")


def accion_reiniciar_vista(paso: dict, ctx: Contexto):
    """Abre y cierra la lista: el juego recoloca la cámara en la vista inicial.
    Solo pulsa Esc si la lista se abrió; si no, Esc abriría el menú de pausa."""
    estado = _abrir_lista(paso, ctx)
    if estado is False:
        ctx.log("  ⚠ No se pudo reiniciar la vista (la lista no se abrió); sigo sin reiniciar")
        return
    if estado is None:
        ctx.log("  (no se puede leer la pantalla; cierro a ciegas)")
    tecla = resolver_tecla("$salir", ctx)
    ctx.log(f"Tecla: {tecla}")
    if not ctx.simulacion:
        _entrada().press(tecla)
    esperar_ms(int(paso.get("ms", 1500)), ctx)
    ctx.offset[0], ctx.offset[1] = 0, 0
    ctx.log("Vista inicial (origen de la calibración)")


def accion_origen_vista(paso: dict, ctx: Contexto):
    """Marca la vista actual como la vista inicial (0, 0) de la calibración."""
    ctx.offset[0], ctx.offset[1] = 0, 0
    ctx.log("Vista inicial (origen de la calibración)")


# Esperas que no se miden en el modo aprendizaje (demasiado cortas o repetidas).
NO_APRENDER = {"bajar_lista", "seleccionar"}


def accion_espera(paso: dict, ctx: Contexto):
    clave = paso.get("espera_de")
    if ctx.aprender and clave and clave not in NO_APRENDER:
        ctx.listo.clear()
        ctx.log(f"⏱ Pulsa {ctx.tecla_listo.upper()} cuando el juego termine la animación")
        inicio = time.perf_counter()
        try:  # pitido corto: avisa de que la app espera tu tecla
            import winsound
            winsound.Beep(880, 60)
        except Exception:
            pass
        while not ctx.listo.is_set():
            comprobar_parada(ctx)
            time.sleep(0.01)
        ms = int((time.perf_counter() - inicio) * 1000)
        ctx.medidos.setdefault(clave, []).append(ms)
        ctx.log(f"   medido: {ms} ms ({clave})")
        return
    ms = paso["ms"]
    if paso.get("desde_marca") and ctx.marca is not None:
        # Cuenta desde la marca (p. ej. desde que bajó el caldero), descontando
        # lo que ya tardaron las teclas intermedias.
        ya = (time.perf_counter() - ctx.marca) * 1000
        ctx.log(f"Espera: {ms} ms desde que bajó el caldero (quedan {max(0, ms - ya):.0f} ms)")
        esperar_ms(max(0, ms - ya), ctx)
        return
    ctx.log(f"Espera: {ms} ms")
    esperar_ms(ms, ctx)


# Tabla de acciones simples. "repetir" lo resuelve el motor porque
# contiene sub-pasos.
ACCIONES = {
    "tecla": accion_tecla,
    "mantener": accion_mantener,
    "clic": accion_clic,
    "arrastre": accion_arrastre,
    "espera": accion_espera,
    "mover": accion_mover,
    "mirar": accion_mirar,
    "origen_vista": accion_origen_vista,
    "abrir_lista": accion_abrir_lista,
    "reinicio_vista": accion_reiniciar_vista,
}

# Campos obligatorios por tipo, para validar la receta antes de empezar.
CAMPOS_REQUERIDOS = {
    "tecla": ["valor"],
    "mantener": ["valor", "ms"],
    "clic": ["x", "y"],
    "arrastre": ["x1", "y1", "x2", "y2"],
    "espera": ["ms"],
    "repetir": ["veces", "pasos"],
    "mover": ["dx", "dy"],
    "mirar": ["objetivo"],
    "origen_vista": [],
    "abrir_lista": [],
    "reinicio_vista": [],
}
