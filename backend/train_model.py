import os
import joblib
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import mean_absolute_error, r2_score
from xgboost import XGBRegressor

# Paths set karo
base_dir = os.path.dirname(os.path.abspath(__file__))
data_path = os.path.join(base_dir, "data", "pharmacy_data.csv")
model_path = os.path.join(base_dir, "model.pkl")

print("Loading pharmacy_data.csv...")
df = pd.read_csv(data_path)

# Date column ko datetime mein badal kar day_of_week aur is_weekend nikaalo
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df["day_of_week"] = df["date"].dt.dayofweek.fillna(0).astype(int)
df["is_weekend"] = df["day_of_week"].isin([5, 6]).astype(int)

# Missing values hata do (safety ke liye)
df = df.dropna(subset=["units_sold", "unit_price", "stock_level", "expiry_days_remaining"])

# Categorical columns ko numbers mein encode karo (XGBoost ke liye)
cat_cols = ["region", "country", "category", "medicine", "age_group"]
encoders = {}

for col in cat_cols:
    le = LabelEncoder()
    df[col + "_enc"] = le.fit_transform(df[col].astype(str))
    encoders[col] = le

# Features (X) aur Target (y)
feature_cols = [
    "year", "month", "day", "day_of_week", "is_weekend",
    "region_enc", "country_enc", "category_enc", "medicine_enc", "age_group_enc",
    "unit_price", "stock_level", "expiry_days_remaining", "covid_flag"
]

X = df[feature_cols]
y = df["units_sold"]

# Train / Test split (80% training, 20% testing)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

print("Training XGBoost Demand Forecasting Model...")
model = XGBRegressor(
    n_estimators=200,
    learning_rate=0.08,
    max_depth=6,
    random_state=42,
    n_jobs=-1
)
model.fit(X_train, y_train)

# Model Evaluate karo
preds = model.predict(X_test)
mae = mean_absolute_error(y_test, preds)
r2 = r2_score(y_test, preds)

print(f"\nModel Training Complete!")
print(f"MAE (Mean Absolute Error): {mae:.2f} units")
print(f"R2 Score: {r2:.4f}")

# Model, encoders aur feature names ek saath save karo
artifact = {
    "model": model,
    "encoders": encoders,
    "feature_cols": feature_cols
}
joblib.dump(artifact, model_path)
print(f"\nSaved trained model to: {model_path}")