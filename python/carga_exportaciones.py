import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

RAIZ = Path(__file__).resolve().parent.parent
ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "datos" / "bd_exportaciones2026.xlsx"

load_dotenv(RAIZ / ".env")
if os.getenv("DB_URL"):
    engine = create_engine(os.getenv("DB_URL"))
else:
    ca = os.getenv("MYSQL_SSL_CA")
    if ca and not Path(ca).is_absolute():
        ca = str(RAIZ / ca)
    engine = create_engine(
        URL.create("mysql+pymysql", username=os.getenv("MYSQL_USUARIO", "estudiante"),
                   password=os.getenv("MYSQL_CLAVE"), host=os.getenv("MYSQL_HOST", "localhost"),
                   port=int(os.getenv("MYSQL_PUERTO", "3306")), database=os.getenv("MYSQL_BD", "exportaciones")),
        connect_args={"ssl": {"ca": ca}} if ca else {})


libro = pd.ExcelFile(ruta)
crudo = pd.read_excel(libro, sheet_name="BD Exportaciones", header=None)
fila_enc = crudo.index[crudo[0].astype(str).str.strip().str.lower() == "periodo"][0]
notas = int(crudo.iloc[:fila_enc].notna().any(axis=1).sum())
df = crudo.iloc[fila_enc + 1:].copy()
df.columns = [str(c).strip() for c in crudo.iloc[fila_enc]]
df = df.dropna(how="all")
n_leidas = len(df)

for col in ["Dolares FOB", "Kilogramos netos", "Cantidad"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
for col in ["Periodo", "Mes", "Codigo departamento origen", "Codigo ALADI pais destino"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
for col in df.columns[df.dtypes == "object"]:
    df[col] = df[col].astype(str).str.strip()

obligatorias = ["Periodo", "Mes", "Codigo departamento origen", "Codigo ALADI pais destino",
                "Codigo partida", "Codigo ciiu rev4", "Dolares FOB", "Kilogramos netos", "Cantidad"]
df = df.dropna(subset=obligatorias).drop_duplicates()
df["Codigo partida"] = df["Codigo partida"].str.zfill(4)
df["Codigo ciiu rev4"] = df["Codigo ciiu rev4"].str.zfill(4)
df["Codigo capitulo"] = df["Codigo capitulo"].str.zfill(2)
n_cargadas = len(df)

cor = pd.read_excel(libro, sheet_name="Correlativa ALADI vs M-49", header=None)
f = cor.index[cor[0].astype(str).str.strip() == "Código M49"][0]
enc = {str(v).strip(): i for i, v in cor.iloc[f].items() if pd.notna(v)}
cor = cor.iloc[f + 1:, [enc["Código M49"], enc["Código ISO - alpha3"], enc["Código ALADI"]]]
cor.columns = ["codigo_m49", "iso3", "id_pais"]
cor = cor.dropna(subset=["id_pais"]).astype({"codigo_m49": int, "id_pais": int})
region = pd.read_csv(RAIZ / "datos" / "region_pais.csv").rename(columns={"codigo_aladi": "id_pais"})[["id_pais", "region"]]

pais = (df[["Codigo ALADI pais destino", "Pais destino"]].drop_duplicates()
        .rename(columns={"Codigo ALADI pais destino": "id_pais", "Pais destino": "nombre"})
        .astype({"id_pais": int})
        .merge(cor, on="id_pais", how="left").merge(region, on="id_pais", how="left"))
sin_cruce = int(pais["codigo_m49"].isna().sum())
pais["codigo_m49"] = pais["codigo_m49"].fillna(0).astype(int)
pais["region"] = pais["region"].fillna("Sin clasificar")

departamento = (df[["Codigo departamento origen", "Departamento origen"]].drop_duplicates()
                .set_axis(["id_departamento", "nombre"], axis=1).astype({"id_departamento": int}))
capitulo = df[["Codigo capitulo", "Nombre capitulo"]].drop_duplicates().set_axis(["id_capitulo", "nombre"], axis=1)
partida = (df[["Codigo partida", "Nombre partida", "Codigo capitulo"]].drop_duplicates()
           .set_axis(["id_partida", "nombre", "id_capitulo"], axis=1))
ciiu = df[["Codigo ciiu rev4", "Descripcion ciiu rev4"]].drop_duplicates().set_axis(["id_ciiu", "descripcion"], axis=1)
unidad = df[["Codigo unidad", "unidad"]].drop_duplicates().set_axis(["id_unidad", "nombre"], axis=1)
nivel = pd.DataFrame({"nombre": sorted(df["Nivel tecnologico"].unique())})
nivel.insert(0, "id_nivel", range(1, len(nivel) + 1))
tipo = pd.DataFrame({"nombre": sorted(df["Tipo de exportacion"].unique())})
tipo.insert(0, "id_tipo", range(1, len(tipo) + 1))
tiempo = df[["Periodo", "Mes"]].drop_duplicates().astype(int).set_axis(["anio", "mes"], axis=1)
tiempo["id_tiempo"] = tiempo["anio"] * 100 + tiempo["mes"]
tiempo["trimestre"] = (tiempo["mes"] - 1) // 3 + 1

hechos = pd.DataFrame({
    "id_tiempo": (df["Periodo"] * 100 + df["Mes"]).astype(int),
    "id_departamento": df["Codigo departamento origen"].astype(int),
    "id_pais": df["Codigo ALADI pais destino"].astype(int),
    "id_tipo": df["Tipo de exportacion"].map(dict(zip(tipo["nombre"], tipo["id_tipo"]))),
    "id_partida": df["Codigo partida"],
    "id_ciiu": df["Codigo ciiu rev4"],
    "id_nivel": df["Nivel tecnologico"].map(dict(zip(nivel["nombre"], nivel["id_nivel"]))),
    "id_unidad": df["Codigo unidad"],
    "dolares_fob": df["Dolares FOB"],
    "kg_netos": df["Kilogramos netos"],
    "cantidad": df["Cantidad"],
})

orden = ["exportacion", "control_fuentes", "tiempo", "unidad", "tipo_exportacion", "nivel_tecnologico",
         "ciiu", "partida", "capitulo", "pais", "departamento"]
with engine.begin() as con:
    for t in orden:
        con.execute(text(f"DELETE FROM {t}"))
    for nombre, tabla in [("departamento", departamento), ("pais", pais), ("capitulo", capitulo),
                          ("partida", partida), ("ciiu", ciiu), ("nivel_tecnologico", nivel),
                          ("tipo_exportacion", tipo), ("unidad", unidad), ("tiempo", tiempo)]:
        tabla.to_sql(nombre, con, if_exists="append", index=False)
    hechos.to_sql("exportacion", con, if_exists="append", index=False, chunksize=2000, method="multi")
    pd.DataFrame([{
        "fuente": "DIAN via SDDE (BD Exportaciones 2026)", "archivo": ruta.name,
        "filas_leidas": n_leidas, "filas_cargadas": n_cargadas, "filas_excluidas": n_leidas - n_cargadas,
        "motivo_exclusion": f"nulos en campos obligatorios o duplicados; {notas} filas de titulo y notas fuera del conteo",
        "actualizacion_fuente": "octubre de 2026", "fecha_carga": datetime.now(),
    }]).to_sql("control_fuentes", con, if_exists="append", index=False)

print("leidas:", n_leidas, "| cargadas:", n_cargadas, "| paises sin cruce con la correlativa:", sin_cruce)
with engine.connect() as con:
    for t in ["departamento", "pais", "capitulo", "partida", "ciiu", "nivel_tecnologico", "tipo_exportacion", "unidad", "tiempo", "exportacion"]:
        print(t, con.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar())
engine.dispose()
