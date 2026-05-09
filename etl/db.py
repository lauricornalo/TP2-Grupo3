from sqlalchemy import create_engine, text

SERVER   = r"lauracornalo\SQLEXPRESS"
DRIVER   = "ODBC Driver 18 for SQL Server"

DB_STAGING = "CentroMas_Staging"
DB_DW      = "CentroMas_DW"

def get_engine(database, fast=False):
    conn_str = (
        f"mssql+pyodbc://{SERVER}/{database}"
        f"?driver={DRIVER.replace(' ', '+')}"
        f"&trusted_connection=yes"
        f"&TrustServerCertificate=yes"
    )
    return create_engine(conn_str, fast_executemany=fast)


engine_staging = get_engine(DB_STAGING, fast=False)   # sin fast: mejor soporte Unicode
engine_dw      = get_engine(DB_DW,      fast=True)

if __name__ == "__main__":
    for nombre, engine in [("Staging", engine_staging), ("DW", engine_dw)]:
        with engine.connect() as conn:
            resultado = conn.execute(text("SELECT DB_NAME()")).scalar()
            print(f"Conexión a {nombre} OK — base activa: {resultado}")
