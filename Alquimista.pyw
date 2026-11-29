"""Lanzador sin consola: haz doble clic en este archivo para abrir la app
sin la ventana negra. (Los .pyw se abren con pythonw.exe.)

Como no hay consola, si la app falla al arrancar se muestra el error en un
cuadro de diálogo y se guarda en error.log."""

import os
import sys
import traceback

# Trabajamos siempre desde la carpeta del proyecto, aunque se abra desde
# un acceso directo.
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

try:
    from main import main
    main()
except Exception:
    detalle = traceback.format_exc()
    with open("error.log", "w", encoding="utf-8") as f:
        f.write(detalle)
    import tkinter as tk
    from tkinter import messagebox
    raiz = tk.Tk()
    raiz.withdraw()
    messagebox.showerror("Laboratorio del Alquimista",
                         "La aplicación no pudo iniciarse.\n\n" + detalle[-800:])
