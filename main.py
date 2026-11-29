"""Punto de entrada: abre la ventana del Laboratorio del Alquimista."""

import ctypes
import tkinter as tk

from ui import App


def main():
    # Evita que Windows escale la ventana borrosa en pantallas HiDPI y
    # hace que las coordenadas de clic coincidan con píxeles reales.
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    raiz = tk.Tk()
    App(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
