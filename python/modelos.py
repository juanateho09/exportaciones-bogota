
import os
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import GridSearchCV, KFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
from sqlalchemy import (URL, Column, Double, Integer, MetaData, String, Table,
                        create_engine, text)

RAIZ = Path(__file__).resolve().parent.parent
SEMILLA = 2026
CATEGORICAS = ["nivel_tecnologico", "sector", "id_capitulo", "pais",
               "region", "mes"]
NUMERICAS = ["log_kg"]

CONSULTA = text("""
SELECT id_exportacion, dolares_fob, kg_netos, nivel_tecnologico,
       id_ciiu, id_capitulo, pais, region, mes
FROM v_exportacion_detalle
WHERE departamento = :departamento AND kg_netos > 0 AND dolares_fob > 0
ORDER BY id_exportacion
""")


def conectar():
    load_dotenv(RAIZ / ".env")
    ca = os.getenv("MYSQL_SSL_CA")
    if ca and not Path(ca).is_absolute():
        ca = str(RAIZ / ca)
    url = URL.create(
        "mysql+pymysql",
        username=os.getenv("MYSQL_USUARIO", "estudiante"),
        password=os.getenv("MYSQL_CLAVE"),
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PUERTO", "3306")),
        database=os.getenv("MYSQL_BD", "exportaciones"),
    )
    return create_engine(url, connect_args={"ssl": {"ca": ca}} if ca else {})


def preparar(df):
    df = df.copy()
    df["y"] = np.log(df["dolares_fob"] / df["kg_netos"])
    df["log_kg"] = np.log(df["kg_netos"])
    df["sector"] = df["id_ciiu"].astype(str).str[:2]  # división CIIU
    df[CATEGORICAS] = df[CATEGORICAS].astype(object).fillna("Sin dato").astype(str)
    return df


def crear_modelos(numericas):
    """Cada modelo con su preprocesamiento y su rejilla de hiperparámetros."""
    prep_lineal = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist",
                              min_frequency=20), CATEGORICAS),
        ("num", StandardScaler(), numericas),
    ])
    prep_arbol = ColumnTransformer([
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value",
                               unknown_value=-1), CATEGORICAS),
        ("num", "passthrough", numericas),
    ])
    return {
        "base_media": (
            Pipeline([("prep", prep_lineal), ("modelo", DummyRegressor())]),
            {},
        ),
        "ridge": (
            Pipeline([("prep", prep_lineal), ("modelo", Ridge())]),
            {"modelo__alpha": [0.1, 1, 10, 100]},
        ),
        "random_forest": (
            Pipeline([("prep", prep_arbol),
                      ("modelo", RandomForestRegressor(
                          n_estimators=150, max_features=0.5,
                          random_state=SEMILLA, n_jobs=-1))]),
            {"modelo__min_samples_leaf": [2, 5, 20]},
        ),
    }


def entrenar(df, numericas, escenario):
    X, y = df[CATEGORICAS + numericas], df["y"]
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, random_state=SEMILLA)
    cv = KFold(n_splits=5, shuffle=True, random_state=SEMILLA)

    metricas, ajustados = [], {}
    for nombre, (pipe, rejilla) in crear_modelos(numericas).items():
        print(f"[{escenario}] entrenando {nombre}...", flush=True)
        busqueda = GridSearchCV(
            pipe, rejilla, cv=cv, refit="rmse",
            scoring={"rmse": "neg_root_mean_squared_error",
                     "mae": "neg_mean_absolute_error"})
        busqueda.fit(X_tr, y_tr)
        i = busqueda.best_index_
        pred = busqueda.predict(X_te)
        ajustados[nombre] = busqueda.best_estimator_
        metricas.append({
            "escenario": escenario,
            "modelo": nombre,
            "parametros": str(busqueda.best_params_),
            "rmse_cv": -busqueda.cv_results_["mean_test_rmse"][i],
            "rmse_cv_sd": busqueda.cv_results_["std_test_rmse"][i],
            "mae_cv": -busqueda.cv_results_["mean_test_mae"][i],
            "rmse_test": root_mean_squared_error(y_te, pred),
            "mae_test": mean_absolute_error(y_te, pred),
        })

    metricas = pd.DataFrame(metricas)
    # El ganador se elige con validación cruzada, no con el conjunto de prueba
    ganador = metricas.loc[metricas["rmse_cv"].idxmin(), "modelo"]
    metricas["es_mejor"] = (metricas["modelo"] == ganador).astype(int)
    mejor = ajustados[ganador]

    predicciones = pd.DataFrame({
        "id_exportacion": df.loc[X_te.index, "id_exportacion"],
        "escenario": escenario,
        "modelo": ganador,
        "log_real": y_te,
        "log_predicho": mejor.predict(X_te),
    })
    predicciones["usd_kg_real"] = np.exp(predicciones["log_real"])
    predicciones["usd_kg_predicho"] = np.exp(predicciones["log_predicho"])

    muestra = X_te.sample(min(5000, len(X_te)), random_state=SEMILLA)
    imp = permutation_importance(
        mejor, muestra, y_te.loc[muestra.index], n_repeats=5,
        scoring="neg_root_mean_squared_error", random_state=SEMILLA)
    importancia = pd.DataFrame({
        "escenario": escenario,
        "modelo": ganador,
        "variable": muestra.columns,
        "importancia": imp.importances_mean,
        "desviacion": imp.importances_std,
    }).sort_values("importancia", ascending=False)

    return metricas, predicciones, importancia


def guardar(engine, nombre, datos, llave):
    """Crea la tabla con llave primaria (el servidor la exige) y la llena."""
    columnas = []
    for col in datos.columns:
        if pd.api.types.is_integer_dtype(datos[col]):
            tipo = Integer
        elif pd.api.types.is_float_dtype(datos[col]):
            tipo = Double
        else:
            tipo = String(200)
        columnas.append(Column(col, tipo, primary_key=col in llave,
                               autoincrement=False))
    tabla = Table(nombre, MetaData(), *columnas)
    tabla.drop(engine, checkfirst=True)
    tabla.create(engine)
    datos.to_sql(nombre, engine, if_exists="append", index=False,
                 chunksize=2000)


def main():
    engine = conectar()
    with engine.connect() as con:
        df = pd.read_sql(CONSULTA, con, params={"departamento": "Bogotá"})
    print(f"Registros para modelar: {len(df):,}")
    df = preparar(df)

    resultados = [entrenar(df, NUMERICAS, "con_tamano_envio"),
                  entrenar(df, [], "sin_tamano_envio")]
    metricas, predicciones, importancia = (
        pd.concat(partes, ignore_index=True) for partes in zip(*resultados))

    guardar(engine, "py_metricas", metricas, ["escenario", "modelo"])
    guardar(engine, "py_predicciones", predicciones,
            ["id_exportacion", "escenario"])
    guardar(engine, "py_importancia", importancia, ["escenario", "variable"])
    print("Tablas py_* guardadas en MySQL")
    engine.dispose()
    print(metricas.drop(columns="parametros").to_string(index=False))
    print(importancia.to_string(index=False))


if __name__ == "__main__":
    main()