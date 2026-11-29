"""Pasos de alto nivel de alquimia y su traducción a pasos básicos.

Flujo de una poción en la mesa de alquimia (primera persona):
  1. abrir_ingredientes         -> (ya en la mesa) I abre «¿Qué ingredientes voy a usar...?»
  2. selección de ingredientes  -> S para bajar, E para seleccionar, X para confirmar.
     La lista va en orden alfabético y solo muestra lo que llevas, así que la
     posición de cada ingrediente se calcula con el inventario.
  3. pasos de la receta: base, caldero, mortero, hervir, destilar, redoma...
     Los ingredientes quedan en sacos en la mesa (saco_1, saco_2...) en el
     orden en que se seleccionaron.
  4. terminar: esperar el cartel y volver a la vista inicial

Cada paso se expande con los "procedimientos" de recetas.json, que son
listas de pasos básicos con marcadores {asi}.
"""

import copy
import re
import unicodedata

_MARCADOR = re.compile(r"\{(\w+)\}")


class ErrorReceta(Exception):
    pass


def clave_orden(nombre: str) -> str:
    """Orden alfabético como el del juego: sin tildes y sin mayúsculas."""
    sin_tildes = "".join(c for c in unicodedata.normalize("NFD", nombre)
                         if unicodedata.category(c) != "Mn")
    return sin_tildes.lower()


def _sustituir(obj, params: dict):
    """Rellena los {marcadores} de un paso (recursivo)."""
    if isinstance(obj, dict):
        nuevo = {k: _sustituir(v, params) for k, v in obj.items()}
        # Recordamos de qué tiempo viene cada espera, para el modo aprendizaje.
        ms = obj.get("ms")
        if obj.get("tipo") == "espera" and isinstance(ms, str):
            m = re.fullmatch(r"\{t_(\w+)\}", ms)
            if m:
                nuevo["espera_de"] = m.group(1)
        return nuevo
    if isinstance(obj, list):
        return [_sustituir(v, params) for v in obj]
    if isinstance(obj, str):
        completo = _MARCADOR.fullmatch(obj)
        if completo:  # "{pos}" -> conserva el tipo (número)
            nombre = completo.group(1)
            if nombre not in params:
                raise ErrorReceta(f"marcador sin valor: {obj}")
            return params[nombre]

        def reemplazo(m):
            if m.group(1) not in params:
                raise ErrorReceta(f"marcador sin valor: {{{m.group(1)}}}")
            return str(params[m.group(1)])
        return _MARCADOR.sub(reemplazo, obj)
    return obj


class Expansor:
    def __init__(self, datos: dict, inventario: list[str] | None = None):
        self.procs = datos.get("procedimientos", {})
        self.config = datos.get("config", {})
        self.ingredientes = datos.get("ingredientes", {})
        self.bases = datos.get("bases", {})
        self.inventario = inventario or []
        self.sacos: dict[str, str] = {}   # "Ortiga" -> "saco_2"
        # Tiempos de espera tras cada acción: config.esperas de recetas.json,
        # sobrescritos por tiempos.json (ventana ⏱ Tiempos) y multiplicados
        # por el factor global. Se usan en los procedimientos como {t_nombre}.
        tiempos = datos.get("_tiempos", {})
        esperas = {**self.config.get("esperas", {}), **tiempos.get("esperas", {})}
        factor = float(tiempos.get("factor", 1.0))
        self.t = {f"t_{k}": int(int(v) * factor) for k, v in esperas.items()}

    # Utilidades --------------------------------------------------------
    def _proc(self, nombre: str, params: dict, nota: str | None = None) -> list:
        if nombre not in self.procs:
            raise ErrorReceta(f"falta el procedimiento '{nombre}' en recetas.json")
        pasos = _sustituir(copy.deepcopy(self.procs[nombre]), {**self.t, **params})
        pasos = self.expandir(pasos)
        if pasos and nota:
            pasos[0] = {**pasos[0], "nota": nota}
        # Las animaciones del juego mueven la cámara: tras cada acción
        # principal se reinicia la vista para no acumular errores.
        if self.config.get("reiniciar_vista") and nombre in self.config.get("reiniciar_tras", []):
            pasos += self._proc("reiniciar_vista", {})
        return pasos

    def nombre_juego(self, ingrediente: str) -> str:
        if ingrediente not in self.ingredientes:
            raise ErrorReceta(f"Ingrediente desconocido: '{ingrediente}' (añádelo a recetas.json)")
        return self.ingredientes[ingrediente].get("juego", ingrediente)

    def _echar(self, ingredientes: list, accion: str, donde: str) -> list:
        pasos = []
        for nombre, cantidad in ingredientes:
            if nombre not in self.sacos:
                raise ErrorReceta(f"'{nombre}' no se seleccionó al principio")
            for i in range(int(cantidad)):
                p = {"saco": self.sacos[nombre], "ingrediente": nombre}
                pasos += self._proc(accion, p, f"{nombre} ({i + 1}/{cantidad}) → {donde}")
        return pasos

    # Selección inicial de ingredientes --------------------------------
    def seleccion(self, receta: dict) -> list:
        necesarios = []
        for p in receta.get("pasos", []):
            if p.get("tipo") in ("caldero", "mortero"):
                for nombre, _ in p.get("ingredientes", []):
                    if nombre not in necesarios:
                        necesarios.append(nombre)
        if not necesarios:
            return []

        lista = sorted(set(self.inventario), key=clave_orden)
        faltan = [self.nombre_juego(n) for n in necesarios if self.nombre_juego(n) not in lista]
        if faltan:
            raise ErrorReceta("Te falta en el inventario: " + ", ".join(faltan)
                              + " (márcalo en el botón Inventario)")

        # Se seleccionan de arriba abajo; ese orden es el de los sacos.
        orden = sorted(necesarios, key=lambda n: lista.index(self.nombre_juego(n)))
        # saco_1 es el saco del primer ingrediente seleccionado (el que va más
        # arriba en la lista), saco_2 el del segundo... En la mesa quedan de
        # derecha a izquierda. "orden_sacos": "inverso" da la vuelta al orden.
        # Las plantas van a los sacos; lo que no es planta (azufre, carbón...)
        # va a otro sitio de la mesa: "lugar" en la tabla de ingredientes
        # ("saco" por defecto, "otro" -> objetivos otro_1, otro_2...).
        # Cada grupo se numera por separado.
        inverso = self.config.get("orden_sacos", "seleccion") == "inverso"
        grupos: dict[str, list[str]] = {}
        for nombre in orden:
            lugar = self.ingredientes[nombre].get("lugar", "saco")
            grupos.setdefault(lugar, []).append(nombre)
        for lugar, nombres in grupos.items():
            n = len(nombres)
            for i, nombre in enumerate(nombres, start=1):
                self.sacos[nombre] = f"{lugar}_{n - i + 1 if inverso else i}"

        pasos, actual = [], 0
        for nombre in orden:
            pos = lista.index(self.nombre_juego(nombre))
            pasos += self._proc("bajar_lista", {"veces": pos - actual},
                                f"Ir a «{self.nombre_juego(nombre)}» (fila {pos + 1})")
            pasos += self._proc("seleccionar", {"ingrediente": nombre})
            actual = pos
        pasos += self._proc("confirmar_ingredientes", {}, "Confirmar ingredientes")
        return pasos

    # Pasos de alto nivel -----------------------------------------------
    def base(self, paso):
        liquido = paso["liquido"]
        if liquido not in self.bases:
            raise ErrorReceta(f"Líquido base desconocido: '{liquido}'")
        vista = self.bases[liquido].get("vista", clave_orden(liquido))
        return self._proc("base", {"vista": vista, "liquido": liquido}, f"Base: {liquido}")

    def caldero(self, paso):
        return self._echar(paso["ingredientes"], "al_caldero", "caldero")

    def mortero(self, paso):
        ingr = paso["ingredientes"]
        pasos = self._echar(ingr, "al_mortero", "mortero")
        # E en el mortero tritura todo lo que tiene; luego se vierte en el caldero.
        pasos += self._proc("moler", {}, "Moler")
        pasos += self._proc("verter_mortero", {}, "Verter el mortero en el caldero")
        return pasos

    def hervir(self, paso):
        vueltas = int(paso["vueltas"])
        ms = vueltas * int(self.config.get("ms_por_vuelta", 10000))
        fuelle = bool(paso.get("fuelle", False))
        nombre = "hervir_con_fuelle" if fuelle else "hervir"
        texto = f"Hervir {vueltas} vuelta(s)" + (" a fuego potente" if fuelle else "")
        return self._proc(nombre, {"vueltas": vueltas, "ms": ms}, texto)

    ESPECIALES = ("base", "caldero", "mortero", "hervir")

    # Entrada -----------------------------------------------------------
    def expandir(self, pasos: list) -> list:
        salida = []
        for paso in pasos:
            tipo = paso.get("tipo")
            if tipo == "repetir":
                salida.append({**paso, "pasos": self.expandir(paso.get("pasos", []))})
            elif tipo in self.ESPECIALES:
                try:
                    salida += getattr(self, tipo)(paso)
                except KeyError as e:
                    raise ErrorReceta(f"paso '{tipo}': falta el campo {e}")
            elif tipo in self.procs:  # destilar, redoma, moler_final, ...
                salida += self._proc(tipo, paso, paso.get("nota", tipo.replace("_", " ").capitalize()))
            else:
                salida.append(paso)
        return salida

    def receta_completa(self, receta: dict) -> list:
        """Receta entera: abrir mesa, elegir ingredientes, pasos, terminar.
        Las recetas con "manual": true (pruebas) se ejecutan tal cual."""
        if receta.get("manual"):
            return self.expandir(receta.get("pasos", []))
        pasos = self._proc("abrir_ingredientes", {}, "Abrir la lista de ingredientes (I)")
        pasos += self.seleccion(receta)
        pasos.append({"tipo": "origen_vista"})  # la cámara está en la vista inicial
        pasos += self.expandir(receta.get("pasos", []))
        pasos += self._proc("terminar", {}, "Terminar")
        return pasos


def resumen(receta: dict) -> tuple[str | None, list[str]]:
    """Devuelve (líquido base, ["2× Ortiga", ...]) a partir de los pasos."""
    base, cuenta = None, {}
    for p in receta.get("pasos", []):
        if p.get("tipo") == "base":
            base = p.get("liquido")
        if p.get("tipo") in ("caldero", "mortero"):
            for nombre, n in p.get("ingredientes", []):
                cuenta[nombre] = cuenta.get(nombre, 0) + int(n)
    return base, [f"{n}× {nombre}" for nombre, n in cuenta.items()]
