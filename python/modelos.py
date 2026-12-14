"""
Modelos para predecir el valor por kilo (USD FOB / kg) de las exportaciones
de Bogotá.

Flujo general:
    1. Leer los registros desde MySQL (vista v_exportacion_detalle).
    2. Preparar la variable objetivo y las variables explicativas.
    3. Entrenar tres modelos (media, Ridge y Random Forest) en dos escenarios:
       con y sin el tamaño del envío como variable.
    4. Elegir el mejor de cada escenario con validación cruzada.
    5. Guardar métricas, predicciones e importancia de variables en tablas
       py_* de la misma base de datos.

La variable objetivo se modela en escala logarítmica, así que los errores
(RMSE y MAE) también están en unidades logarítmicas, no en dólares.
"""

# --- Librería estándar ---
import os                     # leer variables de entorno
from pathlib import Path      # manejar rutas sin depender del sistema operativo

# --- Datos y configuración ---
import numpy as np            # logaritmos y exponenciales
import pandas as pd           # tablas de datos (DataFrame)
from dotenv import load_dotenv  # cargar el archivo .env

# --- Modelado con scikit-learn ---
from sklearn.compose import ColumnTransformer       # un tratamiento por grupo de columnas
from sklearn.dummy import DummyRegressor            # modelo base de referencia
from sklearn.ensemble import RandomForestRegressor  # bosque aleatorio
from sklearn.inspection import permutation_importance  # importancia de variables
from sklearn.linear_model import Ridge              # regresión lineal regularizada
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import GridSearchCV, KFold, train_test_split
from sklearn.pipeline import Pipeline               # encadena preprocesamiento y modelo
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

# --- Base de datos con SQLAlchemy ---
from sqlalchemy import (URL, Column, Double, Integer, MetaData, String, Table,
                        create_engine, text)

# ---------------------------------------------------------------------------
# Configuración general
# ---------------------------------------------------------------------------

# Carpeta raíz del proyecto: dos niveles arriba de este archivo
# (el script está en una subcarpeta y el .env está en la raíz).
RAIZ = Path(__file__).resolve().parent.parent

# Semilla fija para que la partición, la validación cruzada, el bosque y la
# importancia den el mismo resultado en cada ejecución.
SEMILLA = 2026

# Variables explicativas categóricas. "sector" no viene de la base de datos:
# se construye en preparar() a partir de id_ciiu.
CATEGORICAS = ["nivel_tecnologico", "sector", "id_capitulo", "pais",
               "region", "mes"]

# Variable numérica: logaritmo de los kilos del envío (su tamaño).
NUMERICAS = ["log_kg"]

# Consulta SQL:
#   - :departamento es un parámetro; el valor se pasa al ejecutar, lo que
#     evita inyección SQL.
#   - Se exigen kg y dólares positivos porque luego se toma su logaritmo.
#   - ORDER BY garantiza el mismo orden de filas, necesario para que la
#     partición entrenamiento/prueba sea reproducible.
CONSULTA = text("""
SELECT id_exportacion, dolares_fob, kg_netos, nivel_tecnologico,
       id_ciiu, id_capitulo, pais, region, mes
FROM v_exportacion_detalle
WHERE departamento = :departamento AND kg_netos > 0 AND dolares_fob > 0
ORDER BY id_exportacion
""")


# ---------------------------------------------------------------------------
# Conexión a la base de datos
# ---------------------------------------------------------------------------

def conectar():
    """Crea el motor de conexión a MySQL con los datos del archivo .env."""
    # Carga las variables del .env como variables de entorno.
    load_dotenv(RAIZ / ".env")

    # Certificado SSL (opcional). Si la ruta es relativa, se interpreta
    # respecto a la raíz del proyecto y no a la carpeta desde la que se ejecuta.
    ca = os.getenv("MYSQL_SSL_CA")
    if ca and not Path(ca).is_absolute():
        ca = str(RAIZ / ca)

    # URL.create arma la cadena de conexión y maneja bien los caracteres
    # especiales en la contraseña. El segundo argumento de getenv es el valor
    # por defecto si la variable no existe (la clave no tiene uno).
    url = URL.create(
        "mysql+pymysql",  # dialecto MySQL con el controlador PyMySQL
        username=os.getenv("MYSQL_USUARIO", "estudiante"),
        password=os.getenv("MYSQL_CLAVE"),
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PUERTO", "3306")),
        database=os.getenv("MYSQL_BD", "exportaciones"),
    )

    # Solo se configura SSL si se indicó un certificado.
    return create_engine(url, connect_args={"ssl": {"ca": ca}} if ca else {})


# ---------------------------------------------------------------------------
# Preparación de los datos
# ---------------------------------------------------------------------------

def preparar(df):
    """Construye la variable objetivo y las variables derivadas."""
    df = df.copy()  # no modificar el DataFrame original

    # Objetivo: logaritmo del valor unitario (USD FOB por kilo).
    # El logaritmo reduce la asimetría y el peso de los valores extremos.
    df["y"] = np.log(df["dolares_fob"] / df["kg_netos"])

    # Tamaño del envío, también en logaritmo.
    # Ojo: kg_netos aparece además en el denominador de "y", por lo que ambas
    # variables están relacionadas por construcción.
    df["log_kg"] = np.log(df["kg_netos"])

    # Sector: los dos primeros dígitos del código CIIU (división).
    df["sector"] = df["id_ciiu"].astype(str).str[:2]  # división CIIU

    # Todas las categóricas pasan a texto; los vacíos se marcan "Sin dato".
    df[CATEGORICAS] = df[CATEGORICAS].astype(object).fillna("Sin dato").astype(str)
    return df


# ---------------------------------------------------------------------------
# Definición de los modelos
# ---------------------------------------------------------------------------

def crear_modelos(numericas):
    """Cada modelo con su preprocesamiento y su rejilla de hiperparámetros.

    Devuelve un diccionario {nombre: (pipeline, rejilla)}. El parámetro
    "numericas" puede ser una lista vacía (escenario sin tamaño de envío).
    """
    # Preprocesamiento para modelos lineales.
    prep_lineal = ColumnTransformer([
        # One-hot: una columna 0/1 por categoría. Las que aparecen menos de
        # 20 veces se agrupan como "infrecuentes". Una categoría nueva al
        # predecir va a ese grupo si existe; si no, queda toda en ceros.
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist",
                              min_frequency=20), CATEGORICAS),
        # Estandarización (media 0, desviación 1), importante para que la
        # penalización de Ridge sea comparable entre variables.
        ("num", StandardScaler(), numericas),
    ])

    # Preprocesamiento para árboles.
    prep_arbol = ColumnTransformer([
        # Cada categoría se convierte en un número entero (-1 si es nueva).
        # El orden es arbitrario, pero los árboles lo manejan haciendo varios
        # cortes.
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value",
                               unknown_value=-1), CATEGORICAS),
        # Los árboles no necesitan escalar las variables numéricas.
        ("num", "passthrough", numericas),
    ])

    # El prefijo "modelo__" en las rejillas indica que el hiperparámetro
    # pertenece al paso "modelo" del pipeline.
    return {
        # Línea base: siempre predice la media del entrenamiento. Un modelo
        # útil debe superarla con claridad.
        "base_media": (
            Pipeline([("prep", prep_lineal), ("modelo", DummyRegressor())]),
            {},  # no tiene hiperparámetros por ajustar
        ),
        # Regresión lineal con penalización L2. A mayor alpha, coeficientes
        # más pequeños (más regularización).
        "ridge": (
            Pipeline([("prep", prep_lineal), ("modelo", Ridge())]),
            {"modelo__alpha": [0.1, 1, 10, 100]},
        ),
        # Bosque de 150 árboles; en cada división considera el 50 % de las
        # variables. n_jobs=-1 usa todos los núcleos del procesador.
        "random_forest": (
            Pipeline([("prep", prep_arbol),
                      ("modelo", RandomForestRegressor(
                          n_estimators=150, max_features=0.5,
                          random_state=SEMILLA, n_jobs=-1))]),
            # Mínimo de observaciones por hoja: valores altos dan árboles más
            # simples y reducen el sobreajuste.
            {"modelo__min_samples_leaf": [2, 5, 20]},
        ),
    }


# ---------------------------------------------------------------------------
# Entrenamiento y evaluación
# ---------------------------------------------------------------------------

def entrenar(df, numericas, escenario):
    """Entrena y compara los modelos en un escenario.

    Parámetros:
        df        : datos ya preparados.
        numericas : lista de variables numéricas a usar (puede estar vacía).
        escenario : nombre con el que se identifican los resultados.

    Devuelve tres DataFrames: métricas, predicciones e importancia.
    """
    X, y = df[CATEGORICAS + numericas], df["y"]

    # 80 % para entrenar y ajustar; 20 % reservado para la prueba final.
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, random_state=SEMILLA)

    # Validación cruzada de 5 particiones, mezclando las filas.
    cv = KFold(n_splits=5, shuffle=True, random_state=SEMILLA)

    metricas, ajustados = [], {}
    for nombre, (pipe, rejilla) in crear_modelos(numericas).items():
        print(f"[{escenario}] entrenando {nombre}...", flush=True)

        # Prueba cada combinación de la rejilla con validación cruzada.
        # Se calculan RMSE y MAE, pero el RMSE decide (refit="rmse") y con
        # esos parámetros se reentrena sobre todo el 80 %.
        # scikit-learn maximiza puntajes, por eso los errores van en negativo.
        busqueda = GridSearchCV(
            pipe, rejilla, cv=cv, refit="rmse",
            scoring={"rmse": "neg_root_mean_squared_error",
                     "mae": "neg_mean_absolute_error"})
        busqueda.fit(X_tr, y_tr)

        i = busqueda.best_index_        # posición de la mejor combinación
        pred = busqueda.predict(X_te)   # predicciones sobre la prueba
        ajustados[nombre] = busqueda.best_estimator_

        metricas.append({
            "escenario": escenario,
            "modelo": nombre,
            "parametros": str(busqueda.best_params_),
            # El signo menos devuelve los errores a valores positivos.
            "rmse_cv": -busqueda.cv_results_["mean_test_rmse"][i],
            # Variación del RMSE entre las 5 particiones (estabilidad).
            "rmse_cv_sd": busqueda.cv_results_["std_test_rmse"][i],
            "mae_cv": -busqueda.cv_results_["mean_test_mae"][i],
            # "test" en cv_results_ es la partición de validación; estas dos
            # sí son del conjunto de prueba reservado.
            "rmse_test": root_mean_squared_error(y_te, pred),
            "mae_test": mean_absolute_error(y_te, pred),
        })

    metricas = pd.DataFrame(metricas)
    # El ganador se elige con validación cruzada, no con el conjunto de prueba
    ganador = metricas.loc[metricas["rmse_cv"].idxmin(), "modelo"]
    metricas["es_mejor"] = (metricas["modelo"] == ganador).astype(int)
    mejor = ajustados[ganador]

    # Predicciones del ganador, solo para las filas de prueba.
    predicciones = pd.DataFrame({
        "id_exportacion": df.loc[X_te.index, "id_exportacion"],
        "escenario": escenario,
        "modelo": ganador,
        "log_real": y_te,
        "log_predicho": mejor.predict(X_te),
    })
    # La exponencial deshace el logaritmo y devuelve USD por kilo.
    # Nota: la predicción así convertida se parece más a un valor "típico"
    # (media geométrica) que a un promedio en dólares.
    predicciones["usd_kg_real"] = np.exp(predicciones["log_real"])
    predicciones["usd_kg_predicho"] = np.exp(predicciones["log_predicho"])

    # Importancia por permutación: se desordena una variable a la vez y se
    # mide cuánto empeora el RMSE. Cuanto más empeora, más depende el modelo
    # de ella. Se usa una muestra de máximo 5000 filas de prueba para ahorrar
    # tiempo, con 5 repeticiones por variable.
    muestra = X_te.sample(min(5000, len(X_te)), random_state=SEMILLA)
    imp = permutation_importance(
        mejor, muestra, y_te.loc[muestra.index], n_repeats=5,
        scoring="neg_root_mean_squared_error", random_state=SEMILLA)

    importancia = pd.DataFrame({
        "escenario": escenario,
        "modelo": ganador,
        "variable": muestra.columns,
        "importancia": imp.importances_mean,  # aumento medio del RMSE
        "desviacion": imp.importances_std,    # variación entre repeticiones
    }).sort_values("importancia", ascending=False)

    return metricas, predicciones, importancia


# ---------------------------------------------------------------------------
# Escritura de resultados
# ---------------------------------------------------------------------------

def guardar(engine, nombre, datos, llave):
    """Crea la tabla con llave primaria (el servidor la exige) y la llena.

    Parámetros:
        engine : motor de conexión.
        nombre : nombre de la tabla.
        datos  : DataFrame a guardar.
        llave  : columnas que forman la llave primaria.

    Atención: si la tabla ya existe, se borra y se vuelve a crear.
    """
    # Traduce el tipo de cada columna de pandas a un tipo de SQL.
    columnas = []
    for col in datos.columns:
        if pd.api.types.is_integer_dtype(datos[col]):
            tipo = Integer
        elif pd.api.types.is_float_dtype(datos[col]):
            tipo = Double
        else:
            tipo = String(200)  # todo lo demás se guarda como texto
        columnas.append(Column(col, tipo, primary_key=col in llave,
                               autoincrement=False))

    tabla = Table(nombre, MetaData(), *columnas)
    tabla.drop(engine, checkfirst=True)  # borra solo si existe
    tabla.create(engine)

    # "append" porque la tabla ya está creada; inserta en bloques de 2000 filas.
    datos.to_sql(nombre, engine, if_exists="append", index=False,
                 chunksize=2000)


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def main():
    # 1. Leer los datos de Bogotá.
    engine = conectar()
    with engine.connect() as con:
        df = pd.read_sql(CONSULTA, con, params={"departamento": "Bogotá"})
    print(f"Registros para modelar: {len(df):,}")

    # 2. Preparar variables.
    df = preparar(df)

    # 3. Entrenar los dos escenarios. Compararlos muestra cuánto aporta
    #    conocer el tamaño del envío.
    resultados = [entrenar(df, NUMERICAS, "con_tamano_envio"),
                  entrenar(df, [], "sin_tamano_envio")]

    # zip(*resultados) agrupa las métricas de ambos escenarios, luego las
    # predicciones y luego las importancias; concat une cada grupo.
    metricas, predicciones, importancia = (
        pd.concat(partes, ignore_index=True) for partes in zip(*resultados))

    # 4. Guardar en MySQL, indicando la llave primaria de cada tabla.
    guardar(engine, "py_metricas", metricas, ["escenario", "modelo"])
    guardar(engine, "py_predicciones", predicciones,
            ["id_exportacion", "escenario"])
    guardar(engine, "py_importancia", importancia, ["escenario", "variable"])
    print("Tablas py_* guardadas en MySQL")
    engine.dispose()  # cierra las conexiones

    # 5. Mostrar el resumen en consola ("parametros" se omite por ser largo).
    print(metricas.drop(columns="parametros").to_string(index=False))
    print(importancia.to_string(index=False))


# Ejecuta main() solo si el archivo se corre directamente, no al importarlo.
if __name__ == "__main__":
    main()
