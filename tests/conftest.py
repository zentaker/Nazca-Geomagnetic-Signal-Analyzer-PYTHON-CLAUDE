"""Configuración compartida de pytest.

Añade la raíz del proyecto al `sys.path` para que los tests puedan
importar los módulos sin instalación previa.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
