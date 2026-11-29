"""Interfaz con tkinter, con estética de recetario medieval (pergamino,
tinta y lacre). No usa imágenes ni recursos del juego: solo colores y
tipografías incluidas en Windows."""

import queue
import tkinter as tk
from tkinter import font as tkfont

from alquimia import resumen
from motor import (Motor, cargar_recetas, contar_todos, guardar_inventario,
                   guardar_tiempos, guardar_vistas, preparar, vistas_faltantes)
from alquimia import clave_orden
from calibracion import Calibrador
from version import __version__

# --- Paleta "pergamino" --------------------------------------------------
PERGAMINO = "#efe3c4"      # fondo principal
PERGAMINO_OSC = "#e2d1a6"  # paneles
CUERO = "#4a3222"          # marco / cabecera
TINTA = "#2b1d12"          # texto
TINTA_SUAVE = "#6b5440"    # texto secundario
LACRE = "#8e2a1f"          # botón principal / acentos
LACRE_HOVER = "#a8362a"
ORO = "#b8913f"            # detalles
MUSGO = "#4f6b3a"          # éxito
SELECCION = "#c9a96a"

TECLA_PARADA = "f12"


def elegir_fuente(raiz, preferidas, respaldo="Georgia"):
    disponibles = set(tkfont.families(raiz))
    for f in preferidas:
        if f in disponibles:
            return f
    return respaldo


class BotonLacre(tk.Label):
    """Botón plano con efecto hover (los tk.Button no se tiñen bien en Windows)."""

    def __init__(self, padre, texto, comando, fondo=LACRE, hover=LACRE_HOVER, **kw):
        super().__init__(padre, text=texto, bg=fondo, fg=PERGAMINO, cursor="hand2",
                         padx=18, pady=8, **kw)
        self.fondo, self.hover, self.comando = fondo, hover, comando
        self.activo = True
        self.bind("<Enter>", lambda e: self.activo and self.config(bg=self.hover))
        self.bind("<Leave>", lambda e: self.config(bg=self.fondo if self.activo else "#9c8a6e"))
        self.bind("<Button-1>", lambda e: self.activo and self.comando())

    def habilitar(self, si: bool):
        self.activo = si
        self.config(bg=self.fondo if si else "#9c8a6e",
                    cursor="hand2" if si else "arrow")


class App:
    def __init__(self, raiz: tk.Tk):
        self.raiz = raiz
        self.cola = queue.Queue()   # mensajes desde el hilo del motor
        self.recetas: list[dict] = []
        self.datos: dict = {}

        raiz.title(f"Laboratorio del Alquimista v{__version__} — KCD2")
        raiz.geometry("1000x680")
        raiz.minsize(760, 520)
        raiz.configure(bg=CUERO)

        serif = elegir_fuente(raiz, ["Palatino Linotype", "Book Antiqua", "Georgia"])
        titulo = elegir_fuente(raiz, ["Old English Text MT", "Blackadder ITC", serif])
        self.f_titulo = (titulo, 26)
        self.f_sub = (serif, 11, "italic")
        self.f_h = (serif, 14, "bold")
        self.f_txt = (serif, 11)
        self.f_lista = (serif, 12)
        self.f_log = ("Consolas", 9)
        self.f_cuenta = (serif, 20, "bold")

        self.motor = Motor(
            log=lambda m: self.cola.put(("log", m)),
            al_terminar=lambda r: self.cola.put(("fin", r)),
            al_cuenta=lambda n: self.cola.put(("cuenta", n)),
        )

        self._construir()
        self.recargar()
        if self.motor.registrar_parada(TECLA_PARADA):
            self._log(f"Parada de emergencia lista: pulsa {TECLA_PARADA.upper()} en cualquier momento.")
        raiz.protocol("WM_DELETE_WINDOW", self._cerrar)
        raiz.after(50, self._procesar_cola)

    # --- Construcción de la ventana -------------------------------------
    def _construir(self):
        r = self.raiz

        # Cabecera de cuero con título
        cab = tk.Frame(r, bg=CUERO)
        cab.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(cab, text="Laboratorio del Alquimista", font=self.f_titulo,
                 bg=CUERO, fg=ORO).pack(anchor="w")
        tk.Label(cab, text="Recetario automático de pócimas · parada de emergencia: "
                 + TECLA_PARADA.upper(), font=self.f_sub, bg=CUERO, fg=PERGAMINO_OSC).pack(anchor="w")

        # Hoja de pergamino con borde dorado
        marco = tk.Frame(r, bg=ORO, padx=2, pady=2)
        marco.pack(fill="both", expand=True, padx=14, pady=(4, 14))
        hoja = tk.Frame(marco, bg=PERGAMINO, padx=14, pady=12)
        hoja.pack(fill="both", expand=True)
        hoja.columnconfigure(1, weight=1)
        hoja.rowconfigure(1, weight=1)

        # Columna izquierda: recetario
        tk.Label(hoja, text="❦ Recetario", font=self.f_h, bg=PERGAMINO,
                 fg=LACRE).grid(row=0, column=0, sticky="w")
        self.lista = tk.Listbox(
            hoja, font=self.f_lista, bg=PERGAMINO_OSC, fg=TINTA, width=26,
            selectbackground=SELECCION, selectforeground=TINTA, activestyle="none",
            highlightthickness=1, highlightbackground=ORO, highlightcolor=LACRE,
            relief="flat", borderwidth=0, exportselection=False)
        self.lista.grid(row=1, column=0, rowspan=2, sticky="nsew", padx=(0, 14), pady=(4, 0))
        self.lista.bind("<<ListboxSelect>>", lambda e: self._mostrar_detalle())
        self.lista.bind("<Double-Button-1>", lambda e: self.iniciar())

        # Columna derecha: detalle de la receta
        self.lbl_nombre = tk.Label(hoja, text="", font=self.f_h, bg=PERGAMINO,
                                   fg=TINTA, anchor="w")
        self.lbl_nombre.grid(row=0, column=1, sticky="ew")
        self.txt_detalle = tk.Text(hoja, height=9, font=self.f_txt, bg=PERGAMINO,
                                   fg=TINTA, wrap="word", relief="flat",
                                   borderwidth=0, highlightthickness=0)
        self.txt_detalle.grid(row=1, column=1, sticky="nsew", pady=(4, 6))
        self.txt_detalle.tag_configure("suave", foreground=TINTA_SUAVE)
        self.txt_detalle.tag_configure("aviso", foreground=LACRE)

        # Diario (registro de pasos)
        diario = tk.Frame(hoja, bg=PERGAMINO)
        diario.grid(row=2, column=1, sticky="nsew")
        hoja.rowconfigure(2, weight=2)
        tk.Label(diario, text="✒ Diario", font=self.f_h, bg=PERGAMINO,
                 fg=LACRE).pack(anchor="w")
        cont = tk.Frame(diario, bg=ORO, padx=1, pady=1)
        cont.pack(fill="both", expand=True)
        self.txt_log = tk.Text(cont, font=self.f_log, bg="#f6eedb", fg=TINTA,
                               relief="flat", borderwidth=0, wrap="none",
                               state="disabled", padx=6, pady=4)
        barra = tk.Scrollbar(cont, command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.txt_log.pack(fill="both", expand=True)

        # Barra inferior de controles
        ctrl = tk.Frame(hoja, bg=PERGAMINO)
        ctrl.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        self.var_sim = tk.BooleanVar(value=True)
        tk.Checkbutton(ctrl, text="Modo simulación (no envía teclas)",
                       variable=self.var_sim, font=self.f_txt, bg=PERGAMINO, fg=TINTA,
                       activebackground=PERGAMINO, selectcolor=PERGAMINO_OSC
                       ).pack(side="left")
        # Modo aprendizaje: mide los tiempos en vez de esperar.
        self.var_aprender = tk.BooleanVar(value=False)

        def al_marcar_aprender():
            if self.var_aprender.get():
                self.var_sim.set(False)
                tecla = self.datos.get("config", {}).get("tecla_listo", "f8").upper()
                self._log(f"Aprender tiempos: la app hará la poción y, tras cada acción, esperará "
                          f"a que pulses {tecla} cuando el juego termine la animación.")

        tk.Checkbutton(ctrl, text="Aprender tiempos", variable=self.var_aprender,
                       command=al_marcar_aprender, font=self.f_txt, bg=PERGAMINO, fg=TINTA,
                       activebackground=PERGAMINO, selectcolor=PERGAMINO_OSC
                       ).pack(side="left", padx=(10, 0))
        self.lbl_estado = tk.Label(ctrl, text="", font=self.f_cuenta, bg=PERGAMINO, fg=LACRE)
        self.lbl_estado.pack(side="left", padx=16)

        self.btn_parar = BotonLacre(ctrl, "■  Parar", self.parar, fondo=CUERO,
                                    hover="#5e412e", font=self.f_txt)
        self.btn_parar.pack(side="right", padx=(8, 0))
        self.btn_iniciar = BotonLacre(ctrl, "⚗  Iniciar", self.iniciar, font=self.f_txt)
        self.btn_iniciar.pack(side="right", padx=(8, 0))
        self.btn_recargar = BotonLacre(ctrl, "↻  Recargar", self.recargar, fondo=MUSGO,
                                       hover="#5f7f47", font=self.f_txt)
        self.btn_recargar.pack(side="right")
        self.btn_parar.habilitar(False)

        # Segunda fila: inventario y calibración
        extra = tk.Frame(hoja, bg=PERGAMINO)
        extra.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        BotonLacre(extra, "☰  Inventario", self.abrir_inventario, fondo=ORO,
                   hover="#cba455", font=self.f_txt).pack(side="left")
        BotonLacre(extra, "⌖  Calibrar vista", self.abrir_calibracion, fondo=ORO,
                   hover="#cba455", font=self.f_txt).pack(side="left", padx=8)
        BotonLacre(extra, "⏱  Tiempos", self.abrir_tiempos, fondo=ORO,
                   hover="#cba455", font=self.f_txt).pack(side="left")

    # --- Recetas --------------------------------------------------------
    def recargar(self):
        try:
            datos = cargar_recetas()
        except Exception as e:
            self._log(f"✖ No se pudo leer recetas.json: {e}")
            return
        sel = self.lista.curselection()
        self._seleccion_previa = sel[0] if sel else 0
        self.recetas = datos["recetas"]
        self.datos = datos
        self.lista.delete(0, "end")
        for rec in self.recetas:
            pasos, errores = preparar(rec, datos)
            marca = "  ✖" if errores else ("  ✎" if contar_todos(pasos) else "")
            self.lista.insert("end", "  " + rec.get("nombre", "(sin nombre)") + marca)
        if self.recetas:
            previa = getattr(self, "_seleccion_previa", 0)
            self.lista.selection_set(min(previa, len(self.recetas) - 1))
            self.lista.see(min(previa, len(self.recetas) - 1))
        self._mostrar_detalle()
        self._log(f"Recetario cargado: {len(self.recetas)} receta(s).")

    def _receta_actual(self) -> dict | None:
        sel = self.lista.curselection()
        return self.recetas[sel[0]] if sel else None

    def _mostrar_detalle(self):
        rec = self._receta_actual()
        t = self.txt_detalle
        t.configure(state="normal")
        t.delete("1.0", "end")
        if not rec:
            self.lbl_nombre.config(text="")
            t.configure(state="disabled")
            return
        self.lbl_nombre.config(text=rec.get("nombre", ""))
        t.insert("end", rec.get("descripcion", "") + "\n\n")
        base, ingr = resumen(rec)
        if base:
            t.insert("end", "Base: ", "suave")
            t.insert("end", base + "\n")
        ingr = ingr or rec.get("ingredientes")
        if ingr:
            t.insert("end", "Ingredientes: ", "suave")
            t.insert("end", ", ".join(ingr) + "\n")
        pasos, errores = preparar(rec, self.datos)
        t.insert("end", f"Acciones: {len(pasos)}   ·   Tandas: {rec.get('repeticiones', 1)}\n", "suave")
        todos = contar_todos(pasos)
        if todos:
            t.insert("end", f"✎ {todos} acción(es) sin confirmar (TODO): pruébala en simulación.\n", "aviso")
        for e in errores:
            t.insert("end", f"✖ {e}\n", "aviso")
        faltan = vistas_faltantes(pasos, self.datos.get("_vistas", {}))
        if faltan:
            t.insert("end", "⌖ Sin calibrar: " + ", ".join(faltan) + "\n", "aviso")
        t.configure(state="disabled")

    # --- Controles ------------------------------------------------------
    def iniciar(self):
        rec = self._receta_actual()
        if not rec or self.motor.ocupado:
            return
        self._aprendiendo = self.var_aprender.get()
        if self.motor.iniciar(rec, self.datos, simulacion=self.var_sim.get(),
                              aprender=self._aprendiendo):
            self._ocupado(True)
            if not self.var_sim.get():
                self._log("Cambia ahora a la ventana del juego…")

    def parar(self):
        self.motor.parar()

    def _ocupado(self, si: bool):
        self.btn_iniciar.habilitar(not si)
        self.btn_recargar.habilitar(not si)
        self.btn_parar.habilitar(si)

    # --- Ventanas auxiliares --------------------------------------------
    def _ventana(self, titulo: str, tam: str) -> tk.Toplevel:
        v = tk.Toplevel(self.raiz, bg=PERGAMINO, padx=14, pady=12)
        v.title(titulo)
        v.geometry(tam)
        v.transient(self.raiz)
        return v

    def abrir_inventario(self):
        """Marca lo que llevas: la app calcula la fila de cada ingrediente
        en la lista del juego (orden alfabético, solo lo que tienes)."""
        v = self._ventana("Inventario de alquimia", "720x560")
        tk.Label(v, text="☰ ¿Qué llevas encima?", font=self.f_h, bg=PERGAMINO,
                 fg=LACRE).pack(anchor="w")
        tk.Label(v, text="Marca todo lo que aparece en la lista «¿Qué ingredientes voy a usar en la "
                 "pócima?», aunque no lo uses: si falta algo, las filas no cuadran.",
                 font=self.f_sub, bg=PERGAMINO, fg=TINTA_SUAVE, wraplength=680,
                 justify="left").pack(anchor="w", pady=(0, 8))

        cuerpo = tk.Frame(v, bg=PERGAMINO)
        cuerpo.pack(fill="both", expand=True)
        marcas = tk.Frame(cuerpo, bg=PERGAMINO)
        marcas.pack(side="left", fill="both", expand=True)
        orden = tk.Text(cuerpo, width=26, font=self.f_txt, bg=PERGAMINO_OSC, fg=TINTA,
                        relief="flat", highlightthickness=1, highlightbackground=ORO)
        orden.pack(side="right", fill="y")

        conocidos = {i.get("juego", n) for n, i in self.datos.get("ingredientes", {}).items()}
        tengo = set(self.datos.get("_inventario", []))
        variables: dict[str, tk.BooleanVar] = {}

        def refrescar_orden():
            orden.configure(state="normal")
            orden.delete("1.0", "end")
            orden.insert("end", "Orden en el juego:\n\n")
            lista = sorted((n for n, var in variables.items() if var.get()), key=clave_orden)
            for i, n in enumerate(lista, 1):
                orden.insert("end", f"{i:>2}. {n}\n")
            orden.configure(state="disabled")

        def dibujar():
            for w in marcas.winfo_children():
                w.destroy()
            nombres = sorted(set(variables) | conocidos | tengo, key=clave_orden)
            for i, n in enumerate(nombres):
                if n not in variables:
                    variables[n] = tk.BooleanVar(value=n in tengo)
                tk.Checkbutton(marcas, text=n, variable=variables[n], command=refrescar_orden,
                               font=self.f_txt, bg=PERGAMINO, fg=TINTA, anchor="w",
                               activebackground=PERGAMINO, selectcolor=PERGAMINO_OSC
                               ).grid(row=i % 15, column=i // 15, sticky="w", padx=(0, 12))
            refrescar_orden()

        pie = tk.Frame(v, bg=PERGAMINO)
        pie.pack(fill="x", pady=(10, 0))
        nuevo = tk.Entry(pie, font=self.f_txt, bg=PERGAMINO_OSC, fg=TINTA, relief="flat", width=24)
        nuevo.pack(side="left")

        def anadir():
            n = nuevo.get().strip()
            if n:
                variables[n] = tk.BooleanVar(value=True)
                nuevo.delete(0, "end")
                dibujar()

        BotonLacre(pie, "+ Añadir otro", anadir, fondo=MUSGO, hover="#5f7f47",
                   font=self.f_txt).pack(side="left", padx=8)

        def guardar():
            guardar_inventario([n for n, var in variables.items() if var.get()])
            self._log("Inventario guardado.")
            self.recargar()
            v.destroy()

        BotonLacre(pie, "Guardar", guardar, font=self.f_txt).pack(side="right")
        dibujar()

    # Descripción de cada espera (clave de config.esperas en recetas.json)
    TEXTO_ESPERAS = {
        "abrir_ingredientes": "Tras pulsar I (aparece la lista)",
        "bajar_lista": "Entre cada S en la lista",
        "seleccionar": "Tras seleccionar un ingrediente (E)",
        "confirmar_ingredientes": "Tras confirmar ingredientes (X)",
        "mirar": "Tras girar la vista (aparece la etiqueta)",
        "verter_liquido": "Verter el líquido base",
        "coger": "Coger un ingrediente del saco",
        "echar_caldero": "Echar un ingrediente al caldero",
        "poner_mortero": "Dejar un ingrediente en el plato del mortero",
        "mantener_moler": "Cuánto se mantiene E en «Verter y moler»",
        "moler": "Tras moler (animación)",
        "verter_mortero": "Verter el mortero en el caldero",
        "coger_frasco": "Coger el frasco",
        "reiniciar_vista": "Reiniciar la vista (tras abrir y tras cerrar I)",
        "subir_caldero": "Subir el caldero",
        "destilar": "Destilar en el alambique",
        "mantener_verter": "Cuánto se mantiene E para llenar el frasco",
        "verter_frasco": "Tras llenar el frasco",
        "cartel": "Cartel «¡He preparado una pócima!»",
        "salir": "Salir de la mesa",
    }

    def abrir_tiempos(self):
        """Ajuste de las esperas tras cada acción (las animaciones del juego).
        Se guarda en tiempos.json y tiene prioridad sobre recetas.json."""
        v = self._ventana("Tiempos de espera", "620x720")
        base = self.datos.get("config", {}).get("esperas", {})
        guardado = self.datos.get("_tiempos", {})
        # Solo las esperas que existen en recetas.json (se ignoran nombres antiguos)
        actuales = {k: guardado.get("esperas", {}).get(k, ms) for k, ms in base.items()}

        tk.Label(v, text="⏱ Tiempos de espera (milisegundos)", font=self.f_h,
                 bg=PERGAMINO, fg=LACRE).pack(anchor="w")
        tk.Label(v, text="Lo que espera la app después de cada acción, para que el juego termine "
                 "la animación. Si una acción se pierde, súbele el tiempo. 1000 ms = 1 s.",
                 font=self.f_sub, bg=PERGAMINO, fg=TINTA_SUAVE, wraplength=580,
                 justify="left").pack(anchor="w", pady=(0, 8))

        rejilla = tk.Frame(v, bg=PERGAMINO)
        rejilla.pack(fill="both", expand=True)
        variables: dict[str, tk.StringVar] = {}
        for i, (clave, ms) in enumerate(actuales.items()):
            tk.Label(rejilla, text=self.TEXTO_ESPERAS.get(clave, clave), font=self.f_txt,
                     bg=PERGAMINO, fg=TINTA, anchor="w").grid(row=i, column=0, sticky="w")
            variables[clave] = tk.StringVar(value=str(ms))
            tk.Spinbox(rejilla, from_=0, to=60000, increment=250, width=8,
                       textvariable=variables[clave], font=self.f_txt, bg=PERGAMINO_OSC,
                       fg=TINTA, relief="flat", buttonbackground=PERGAMINO_OSC
                       ).grid(row=i, column=1, sticky="e", padx=(12, 0), pady=1)

        pie = tk.Frame(v, bg=PERGAMINO)
        pie.pack(fill="x", pady=(10, 0))
        tk.Label(pie, text="Multiplicar todo ×", font=self.f_txt, bg=PERGAMINO,
                 fg=TINTA).pack(side="left")
        factor = tk.StringVar(value=str(guardado.get("factor", 1.0)))
        tk.Spinbox(pie, from_=0.5, to=4.0, increment=0.25, width=5, textvariable=factor,
                   font=self.f_txt, bg=PERGAMINO_OSC, fg=TINTA, relief="flat",
                   buttonbackground=PERGAMINO_OSC).pack(side="left", padx=6)

        def restaurar():
            for clave, var in variables.items():
                var.set(str(base.get(clave, var.get())))
            factor.set("1.0")

        def guardar():
            try:
                esperas = {c: int(float(var.get())) for c, var in variables.items()}
                f = float(factor.get().replace(",", "."))
            except ValueError:
                self._log("✖ Hay un tiempo que no es un número.")
                return
            # Solo se guardan los que difieren de recetas.json
            cambios = {c: ms for c, ms in esperas.items() if base.get(c) != ms}
            guardar_tiempos({"factor": f, "esperas": cambios})
            self._log(f"Tiempos guardados ({len(cambios)} cambiados, factor ×{f}).")
            self.recargar()
            v.destroy()

        BotonLacre(pie, "Guardar", guardar, font=self.f_txt).pack(side="right")
        BotonLacre(pie, "Valores por defecto", restaurar, fondo=MUSGO, hover="#5f7f47",
                   font=self.f_txt).pack(side="right", padx=8)

    def abrir_calibracion(self):
        """Ventana de calibración: el teclado numérico gira la cámara del
        juego y se guarda el giro necesario para mirar a cada utensilio."""
        if self.motor.ocupado:
            return
        v = self._ventana("Calibrar vista", "660x600")
        vistas = dict(self.datos.get("_vistas", {}))
        objetivos = self.datos.get("objetivos", [])

        cola: queue.Queue = queue.Queue()
        try:
            cal = Calibrador(lambda ev, dato: cola.put((ev, dato)),
                             self.datos.get("teclas_calibracion"))
        except ValueError as e:
            self._log(f"✖ {e}")
            v.destroy()
            return
        k = cal.ayuda()

        tk.Label(v, text="⌖ Calibrar vista", font=self.f_h, bg=PERGAMINO, fg=LACRE).pack(anchor="w")
        tk.Label(v, justify="left", font=self.f_txt, bg=PERGAMINO, fg=TINTA, wraplength=600, text=(
            "1. En el juego, entra en la mesa, pulsa I, elige cualquier ingrediente y confirma con X. "
            "No toques el ratón desde ese momento.\n"
            f"2. Pulsa {k['origen']}: esa es la vista inicial.\n"
            f"3. El objetivo marcado en la lista es el que se guarda ({k['objetivo_anterior']} / "
            f"{k['objetivo_siguiente']} lo cambia sin salir del juego). Gira con {k['arriba']} "
            f"{k['abajo']} {k['izquierda']} {k['derecha']} hasta que salga su etiqueta y pulsa "
            f"{k['guardar']} para guardarlo; pasa solo al siguiente. "
            f"{k['paso_mas']} / {k['paso_menos']} cambia el tamaño del paso.\n"
            "   Sacos: selecciona 3 plantas. saco_1 es el saco del ingrediente que va más arriba "
            "en la lista (lo dice su etiqueta), saco_2 el segundo y saco_3 el tercero. Lo que no "
            "es planta (azufre, carbón, salitre...) va a otro sitio: otro_1, otro_2, otro_3, con "
            "la misma regla (selecciona 3 de esos para verlos).\n"
            f"4. {k['ir_objetivo']} va al objetivo elegido y {k['volver_origen']} vuelve a la "
            "vista inicial, para comprobar.")
        ).pack(anchor="w", pady=(4, 8))

        cuerpo = tk.Frame(v, bg=PERGAMINO)
        cuerpo.pack(fill="both", expand=True)
        lista = tk.Listbox(cuerpo, font=self.f_lista, bg=PERGAMINO_OSC, fg=TINTA,
                           selectbackground=SELECCION, selectforeground=TINTA,
                           activestyle="none", relief="flat", highlightthickness=1,
                           highlightbackground=ORO, exportselection=False)
        lista.pack(side="left", fill="both", expand=True)
        estado = tk.Label(cuerpo, font=self.f_cuenta, bg=PERGAMINO, fg=LACRE, justify="left",
                          text="Vista: (0, 0)\nPaso: 40 px")
        estado.pack(side="left", padx=16, anchor="n")

        def pintar_lista():
            sel = lista.curselection()
            lista.delete(0, "end")
            for o in objetivos:
                pos = vistas.get(o)
                lista.insert("end", f"  {o:<14} " + (f"({pos[0]:+}, {pos[1]:+})" if pos else "—"))
            lista.selection_set(sel[0] if sel else 0)
            elegir()

        def elegir(*_):
            sel = lista.curselection()
            cal.objetivo = vistas.get(objetivos[sel[0]]) if sel else None

        lista.bind("<<ListboxSelect>>", elegir)

        def procesar():
            if not v.winfo_exists():
                return
            try:
                while True:
                    ev, dato = cola.get_nowait()
                    if ev == "offset" or ev == "paso":
                        estado.config(text=f"Vista: ({cal.offset[0]:+}, {cal.offset[1]:+})\n"
                                           f"Paso: {cal.paso} px")
                    elif ev == "guardar":
                        sel = lista.curselection()
                        if sel:
                            vistas[objetivos[sel[0]]] = list(dato)
                            guardar_vistas(vistas)
                            self._log(f"Vista guardada: {objetivos[sel[0]]} = {dato}")
                            siguiente = min(sel[0] + 1, len(objetivos) - 1)
                            lista.selection_clear(0, "end")
                            lista.selection_set(siguiente)
                            pintar_lista()
                    elif ev == "objetivo":
                        sel = lista.curselection()
                        nuevo = ((sel[0] if sel else 0) + dato) % len(objetivos)
                        lista.selection_clear(0, "end")
                        lista.selection_set(nuevo)
                        lista.see(nuevo)
                        elegir()
                        self._log(f"Objetivo: {objetivos[nuevo]}")
                    elif ev == "log":
                        self._log(dato)
            except queue.Empty:
                pass
            v.after(50, procesar)

        def cerrar():
            cal.desactivar()
            self.recargar()
            v.destroy()

        v.protocol("WM_DELETE_WINDOW", cerrar)
        pintar_lista()
        if cal.activar():
            self._log("Calibración activa: usa las flechas con el juego delante.")
        procesar()

    # --- Registro y cola de eventos -------------------------------------
    def _log(self, msg: str):
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", msg + "\n")
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")

    def _procesar_cola(self):
        # Los callbacks del motor llegan desde otro hilo; aquí se aplican
        # en el hilo de tkinter, que es el único que puede tocar widgets.
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == "log":
                    self._log(dato)
                elif tipo == "cuenta":
                    self.lbl_estado.config(text=f"{dato}…" if dato else "", fg=LACRE)
                elif tipo == "fin":
                    self._ocupado(False)
                    textos = {"ok": ("¡Pócima preparada!", MUSGO),
                              "detenido": ("Detenido", LACRE),
                              "error": ("Error", LACRE)}
                    texto, color = textos.get(dato, ("", TINTA))
                    self.lbl_estado.config(text=texto, fg=color)
                    if getattr(self, "_aprendiendo", False):
                        self._aprendiendo = False
                        self.var_aprender.set(False)
                        self.recargar()  # carga los tiempos recién aprendidos
        except queue.Empty:
            pass
        self.raiz.after(50, self._procesar_cola)

    def _cerrar(self):
        self.motor.parar()
        self.motor.liberar_parada()
        self.raiz.destroy()
