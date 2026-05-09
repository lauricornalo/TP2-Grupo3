"""
reset.py — Borra y recrea desde cero las bases CentroMas_DW y CentroMas_Staging.
Útil para demostraciones: garantiza un estado limpio antes de run_all.py.
"""
import sys
import os
import importlib.util

ROOT = os.path.dirname(__file__)
sys.path.insert(0, ROOT)


def cargar_setup():
    ruta = os.path.join(ROOT, "etl", "00_setup.py")
    spec = importlib.util.spec_from_file_location("setup", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


if __name__ == "__main__":
    print("=== RESET — Recrea DW y Staging desde cero ===")
    respuesta = input("¿Confirmar reset completo? (s/N): ").strip().lower()
    if respuesta != "s":
        print("Reset cancelado.")
        sys.exit(0)

    setup = cargar_setup()

    import pyodbc
    SERVER = r"lauracornalo\SQLEXPRESS"
    DRIVER = "ODBC Driver 18 for SQL Server"

    conn = pyodbc.connect(
        f"DRIVER={{{DRIVER}}};SERVER={SERVER};DATABASE=master;"
        "Trusted_Connection=yes;TrustServerCertificate=yes;"
    )
    conn.autocommit = True
    cursor = conn.cursor()

    for db in ("CentroMas_DW", "CentroMas_Staging"):
        print(f"  Eliminando {db} ...")
        cursor.execute(f"""
            IF EXISTS (SELECT name FROM sys.databases WHERE name = N'{db}')
            BEGIN
                ALTER DATABASE [{db}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
                DROP DATABASE [{db}];
            END
        """)
    cursor.close()
    conn.close()
    print("  Bases eliminadas.")

    print("  Recreando ...")
    setup.main()
    print("=== Reset completado. Listo para run_all.py ===")
