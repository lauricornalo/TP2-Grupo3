"""
run_all.py — Ejecuta el pipeline ETL completo en orden.
"""
import sys
import os
import importlib.util

ROOT = os.path.dirname(__file__)
sys.path.insert(0, ROOT)

PASOS = [
    ("00 — Setup BD",              "etl/00_setup.py"),
    ("01 — Staging (crudos)",      "etl/01_staging.py"),
    ("06 — Calidad clientes",      "etl/06_calidad_clientes.py"),
    ("07 — Calidad productos",     "etl/07_calidad_productos.py"),
    ("02 — Dimensiones",           "etl/02_dimensiones.py"),
    ("03 — Hechos",                "etl/03_hechos.py"),
    ("04 — SCD",                   "etl/04_scd.py"),
    ("05 — Incremental",           "etl/05_incremental.py"),
]


def cargar_y_ejecutar(nombre_paso, ruta_relativa):
    ruta = os.path.join(ROOT, ruta_relativa)
    spec = importlib.util.spec_from_file_location(nombre_paso, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    modulo.main()


if __name__ == "__main__":
    print("=" * 50)
    print("   ETL CentroMás DW — Pipeline completo")
    print("=" * 50)
    for nombre, ruta in PASOS:
        print(f"\n>>> {nombre}")
        cargar_y_ejecutar(nombre, ruta)
    print("\n" + "=" * 50)
    print("   Pipeline finalizado OK")
    print("=" * 50)
