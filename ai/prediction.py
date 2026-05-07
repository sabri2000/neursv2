import pandas as pd
from sklearn.linear_model import LinearRegression
from database.db import get_db_connection

# charger données depuis VIEW
def load_data():
    conn = get_db_connection()
    df = pd.read_sql("SELECT * FROM ai_view", conn)
    conn.close()
    return df


# entraîner modèle
def train_model():
    df = load_data()

    X = df[["appointments", "doctors_available"]]
    y = df["patients"]

    model = LinearRegression()
    model.fit(X, y)

    return model


# prédiction
def predict_patients(appointments, doctors):
    model = train_model()

    prediction = model.predict([[appointments, doctors]])
    return float(prediction[0])