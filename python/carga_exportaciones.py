"""
Carga de la base de exportaciones (XLSX) a MySQL.

Que hace, en orden:
  1. Se conecta a MySQL (en la nube o local) leyendo las credenciales del archivo .env.
  2. Lee el Excel, ubica el encabezado real y deja los datos en un DataFrame.
  3. Convierte tipos, normaliza codigos, elimina nulos y duplicados.
  4. Construye las tablas de dimensiones y la tabla de hechos (esquema en estrella).
  5. Borra el contenido anterior y carga todo en UNA sola transaccion.
  6. Registra en control_fuentes cuantas filas se leyeron, cargaron y excluyeron.

Uso:
    python python/carga_exportaciones.py                  # usa datos/bd_exportaciones2026.xlsx
    python python/carga_exportaciones.py otra_ruta.xlsx   # usa otro archivo

Las credenciales NUNCA van en este archivo: se leen de .env (ver .env.example).
"""
import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

# --------------------------------------------------------------------------
# 1. Rutas y conexion
# --------------------------------------------------------------------------
# RAIZ = carpeta del proyecto (un nivel arriba de python/).
RAIZ = Path(__file__).resolve().parent.parent
# Si se pasa una ruta por consola se usa; si no, el XLSX por defecto del repositorio.
ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "datos" / "bd_exportaciones2026.xlsx"

# Lee las variables de entorno desde el archivo .env (excluido de Git).
load_dotenv(RAIZ / ".env")
if os.getenv("DB_URL"):
    # Plan B: una URL completa (por ejemplo SQLite para pruebas locales).
    engine = create_engine(os.getenv("DB_URL"))
else:
    # Ruta del certificado SSL de Aiven; si es relativa, se resuelve desde la raiz.
    ca = os.getenv("MYSQL_SSL_CA")
    if ca and not Path(ca).is_absolute():
        ca = str(RAIZ / ca)
    # URL.create arma la conexion sin pegar la clave en un texto (evita problemas
    # con caracteres especiales). Los valores por defecto sirven para MySQL local.
    engine = create_engine(
        URL.create("mysql+pymysql", username=os.getenv("MYSQL_USUARIO", "estudiante"),
                   password=os.getenv("MYSQL_CLAVE"), host=os.getenv("MYSQL_HOST", "localhost"),
                   port=int(os.getenv("MYSQL_PUERTO", "3306")), database=os.getenv("MYSQL_BD", "exportaciones")),
        # La nube exige conexion cifrada: se pasa el certificado de la CA.
        connect_args={"ssl": {"ca": ca}} if ca else {})


# --------------------------------------------------------------------------
# 2. Lectura del Excel
# --------------------------------------------------------------------------
libro = pd.ExcelFile(ruta)
# header=None porque la hoja trae filas de titulo y notas antes del encabezado real.
crudo = pd.read_excel(libro, sheet_name="BD Exportaciones", header=None)
# El encabezado es la fila cuya primera celda dice "periodo".
fila_enc = crudo.index[crudo[0].astype(str).str.strip().str.lower() == "periodo"][0]
# Cuenta las filas de titulo/notas que quedan antes del encabezado (para el control).
notas = int(crudo.iloc[:fila_enc].notna().any(axis=1).sum())
# Los datos empiezan en la fila siguiente al encabezado.
df = crudo.iloc[fila_enc + 1:].copy()
df.columns = [str(c).strip() for c in crudo.iloc[fila_enc]]
df = df.dropna(how="all")       # quita filas completamente vacias
n_leidas = len(df)              # filas leidas antes de limpiar

# --------------------------------------------------------------------------
# 3. Limpieza y control de calidad
# --------------------------------------------------------------------------
# Medidas a numerico; lo que no se pueda convertir queda como NaN y se descarta mas abajo.
for col in ["Dolares FOB", "Kilogramos netos", "Cantidad"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
# Lo mismo para periodo, mes y codigos numericos.
for col in ["Periodo", "Mes", "Codigo departamento origen", "Codigo ALADI pais destino"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
# Los textos: quita espacios al inicio y al final.
for col in df.columns[df.dtypes == "object"]:
    df[col] = df[col].astype(str).str.strip()

# Campos sin los cuales un registro no sirve: si falta alguno, se excluye la fila.
obligatorias = ["Periodo", "Mes", "Codigo departamento origen", "Codigo ALADI pais destino",
                "Codigo partida", "Codigo ciiu rev4", "Dolares FOB", "Kilogramos netos", "Cantidad"]
df = df.dropna(subset=obligatorias).drop_duplicates()
# Recupera los ceros a la izquierda que Excel pierde ("101" -> "0101").
df["Codigo partida"] = df["Codigo partida"].str.zfill(4)
df["Codigo ciiu rev4"] = df["Codigo ciiu rev4"].str.zfill(4)
df["Codigo capitulo"] = df["Codigo capitulo"].str.zfill(2)
n_cargadas = len(df)            # filas que sobreviven a la limpieza

# --------------------------------------------------------------------------
# 4. Dimensiones
# --------------------------------------------------------------------------
# Hoja "Correlativa ALADI vs M-49": enlaza el codigo ALADI de cada pais con el
# codigo de la ONU (M49) y el ISO de 3 letras.
cor = pd.read_excel(libro, sheet_name="Correlativa ALADI vs M-49", header=None)
f = cor.index[cor[0].astype(str).str.strip() == "Código M49"][0]       # fila del encabezado
enc = {str(v).strip(): i for i, v in cor.iloc[f].items() if pd.notna(v)}  # nombre de columna -> posicion
cor = cor.iloc[f + 1:, [enc["Código M49"], enc["Código ISO - alpha3"], enc["Código ALADI"]]]
cor.columns = ["codigo_m49", "iso3", "id_pais"]
cor = cor.dropna(subset=["id_pais"]).astype({"codigo_m49": int, "id_pais": int})
# Region (continente) de cada pais: archivo propio, derivado del ISO3.
region = pd.read_csv(RAIZ / "datos" / "region_pais.csv").rename(columns={"codigo_aladi": "id_pais"})[["id_pais", "region"]]

# Pais: una fila por pais, con su codigo M49 y su region.
pais = (df[["Codigo ALADI pais destino", "Pais destino"]].drop_duplicates()
        .rename(columns={"Codigo ALADI pais destino": "id_pais", "Pais destino": "nombre"})
        .astype({"id_pais": int})
        .merge(cor, on="id_pais", how="left").merge(region, on="id_pais", how="left"))
sin_cruce = int(pais["codigo_m49"].isna().sum())    # paises que no cruzaron con la correlativa
pais["codigo_m49"] = pais["codigo_m49"].fillna(0).astype(int)
pais["region"] = pais["region"].fillna("Sin clasificar")   # si falta region, se marca asi

# Dimensiones simples: se toman los valores unicos de cada par codigo-nombre.
departamento = (df[["Codigo departamento origen", "Departamento origen"]].drop_duplicates()
                .set_axis(["id_departamento", "nombre"], axis=1).astype({"id_departamento": int}))
capitulo = df[["Codigo capitulo", "Nombre capitulo"]].drop_duplicates().set_axis(["id_capitulo", "nombre"], axis=1)
# La partida lleva su capitulo: cada partida pertenece a uno solo (partida -> capitulo).
partida = (df[["Codigo partida", "Nombre partida", "Codigo capitulo"]].drop_duplicates()
           .set_axis(["id_partida", "nombre", "id_capitulo"], axis=1))
ciiu = df[["Codigo ciiu rev4", "Descripcion ciiu rev4"]].drop_duplicates().set_axis(["id_ciiu", "descripcion"], axis=1)
unidad = df[["Codigo unidad", "unidad"]].drop_duplicates().set_axis(["id_unidad", "nombre"], axis=1)
# Nivel tecnologico y tipo de exportacion no traen codigo: se les asigna un id 1..n.
# "Sin informacion" y "Otras transacciones" quedan como categorias propias.
nivel = pd.DataFrame({"nombre": sorted(df["Nivel tecnologico"].unique())})
nivel.insert(0, "id_nivel", range(1, len(nivel) + 1))
tipo = pd.DataFrame({"nombre": sorted(df["Tipo de exportacion"].unique())})
tipo.insert(0, "id_tipo", range(1, len(tipo) + 1))
# Tiempo: la clave es anio*100 + mes (por ejemplo, 202603), util para ordenar.
tiempo = df[["Periodo", "Mes"]].drop_duplicates().astype(int).set_axis(["anio", "mes"], axis=1)
tiempo["id_tiempo"] = tiempo["anio"] * 100 + tiempo["mes"]
tiempo["trimestre"] = (tiempo["mes"] - 1) // 3 + 1

# --------------------------------------------------------------------------
# 5. Tabla de hechos
# --------------------------------------------------------------------------
# Cada fila: llaves de las dimensiones + las tres medidas. El nivel tecnologico y
# el CIIU van aqui y no en la partida porque no dependen de ella.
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

# --------------------------------------------------------------------------
# 6. Carga en MySQL (una sola transaccion)
# --------------------------------------------------------------------------
# Orden de borrado: primero las tablas que dependen de otras (hechos), por las
# claves foraneas. Cuidado: esto VACIA las tablas antes de recargar.
orden = ["exportacion", "control_fuentes", "tiempo", "unidad", "tipo_exportacion", "nivel_tecnologico",
         "ciiu", "partida", "capitulo", "pais", "departamento"]
# engine.begin() abre una transaccion: si algo falla, se revierte todo y la base
# no queda a medias.
with engine.begin() as con:
    for t in orden:
        con.execute(text(f"DELETE FROM {t}"))
    # Orden de carga: primero las dimensiones (las que se referencian), luego los hechos.
    for nombre, tabla in [("departamento", departamento), ("pais", pais), ("capitulo", capitulo),
                          ("partida", partida), ("ciiu", ciiu), ("nivel_tecnologico", nivel),
                          ("tipo_exportacion", tipo), ("unidad", unidad), ("tiempo", tiempo)]:
        tabla.to_sql(nombre, con, if_exists="append", index=False)
    # Los hechos se insertan por bloques de 2000 filas para no saturar el servidor.
    hechos.to_sql("exportacion", con, if_exists="append", index=False, chunksize=2000, method="multi")
    # Registro de control: cuantas filas se leyeron, cargaron y excluyeron, y de donde vienen.
    pd.DataFrame([{
        "fuente": "DIAN via SDDE (BD Exportaciones 2026)", "archivo": ruta.name,
        "filas_leidas": n_leidas, "filas_cargadas": n_cargadas, "filas_excluidas": n_leidas - n_cargadas,
        "motivo_exclusion": f"nulos en campos obligatorios o duplicados; {notas} filas de titulo y notas fuera del conteo",
        "actualizacion_fuente": "octubre de 2026", "fecha_carga": datetime.now(),
    }]).to_sql("control_fuentes", con, if_exists="append", index=False)

# --------------------------------------------------------------------------
# 7. Verificacion
# --------------------------------------------------------------------------
print("leidas:", n_leidas, "| cargadas:", n_cargadas, "| paises sin cruce con la correlativa:", sin_cruce)
# Cuenta las filas de cada tabla para confirmar que la carga quedo completa.
with engine.connect() as con:
    for t in ["departamento", "pais", "capitulo", "partida", "ciiu", "nivel_tecnologico", "tipo_exportacion", "unidad", "tiempo", "exportacion"]:
        print(t, con.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar())
engine.dispose()
