"""Compatibilidad para importaciones antiguas del buscador.

La implementación oficial de BuscadorAcademico se encuentra en el módulo
buscador.py de la raíz del proyecto. Este módulo solo la reexporta.
"""

from buscador import BuscadorAcademico

__all__ = ["BuscadorAcademico"]
