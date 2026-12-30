import os
import joblib
import pandas as pd
import numpy as np
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # React frontend (localhost:5173) ko connect karne ke liye
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

# Paths
base_dir = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(base_dir, "model.pkl")
data_path = os.path.join(base_dir, "data", "pharmacy_data.csv")

# Trained model aur encoders load karo
artifact = joblib.load(model_path)
model = artifact["model"]
encoders = artifact["encoders"]
feature_cols = artifact["feature_cols"]

# Dataset load karo dashboard ke liye
df = pd.read_csv(data_path)
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df["day_of_week"] = df["date"].dt.day_of_week.fillna(0).astype(int)
df["is_weekend"] = df["day_of_week"].isin([5, 6]).astype(int)

UPLOAD_REQUIRED_COLUMNS = [
    "medicine",
    "stock_level",
    "unit_price",
    "expiry_days_remaining",
]
MAX_UPLOAD_ROWS = 5000


def analyze_expiry_risk(stock_level, predicted_demand, expiry_days, unit_price):
    """Stock vs Predicted Demand + Expiry Days se Risk aur Savings nikaalo."""
    # Unsold stock estimate (agar expiry tak saara na bike)
    effective_demand = max(1, predicted_demand)
    days_of_supply = stock_level / (effective_demand / 30.0) if effective_demand > 0 else 999

    excess_units = max(0, int(stock_level - effective_demand))
    potential_loss = round(excess_units * unit_price, 2)

    if expiry_days <= 120 and excess_units > 0:
        risk = "High"
        discount = 25
        action = f"Apply {discount}% discount or B2B transfer immediately"
        recovered = round(potential_loss * (1 - discount / 100.0) * 0.85, 2)
    elif expiry_days <= 240 and excess_units > 0:
        risk = "Medium"
        discount = 15
        action = f"Bundle offer / {discount}% markdown"
        recovered = round(potential_loss * (1 - discount / 100.0) * 0.90, 2)
    else:
        risk = "Low"
        discount = 0
        action = "Healthy stock — monitor normally"
        recovered = 0.0

    return {
        "risk_level": risk,
        "excess_units": excess_units,
        "potential_loss": potential_loss,
        "recoverable_savings": recovered,
        "recommended_discount": discount,
        "suggested_action": action,
        "days_of_supply": round(days_of_supply, 1),
    }


@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "SupplyGuard Pharma API is running!"})


@app.route("/api/dashboard-summary", methods=["GET"])
def dashboard_summary():
    # Country and region filters are independent; either can be used alone.
    country = request.args.get("country", "All")
    region = request.args.get("region", "All")
    sample_df = df.copy()
    if country != "All" and "country" in sample_df.columns:
        sample_df = sample_df[sample_df["country"] == country]
    if region != "All" and "region" in sample_df.columns:
        sample_df = sample_df[sample_df["region"] == region]

    # Latest 25 records le kar fast demo prediction karo
    latest = sample_df.sort_values("date", ascending=False).head(25).copy()

    # Encode categorical features
    for col, le in encoders.items():
        latest[col + "_enc"] = latest[col].astype(str).map(
            lambda x: le.transform([x])[0] if x in le.classes_ else 0
        )

    latest["predicted_demand"] = np.maximum(
        0, np.round(model.predict(latest[feature_cols]))
    ).astype(int)

    items = []
    total_loss = 0.0
    total_recoverable = 0.0
    high_risk_count = 0

    for _, row in latest.iterrows():
        analysis = analyze_expiry_risk(
            stock_level=int(row["stock_level"]),
            predicted_demand=int(row["predicted_demand"]),
            expiry_days=int(row["expiry_days_remaining"]),
            unit_price=float(row["unit_price"]),
        )
        total_loss += analysis["potential_loss"]
        total_recoverable += analysis["recoverable_savings"]
        if analysis["risk_level"] == "High":
            high_risk_count += 1

        items.append({
            "date": row["date"].strftime("%Y-%m-%d"),
            "medicine": row["medicine"],
            "category": row["category"],
            "country": row["country"],
            "region": row["region"],
            "stock_level": int(row["stock_level"]),
            "predicted_demand": int(row["predicted_demand"]),
            "unit_price": round(float(row["unit_price"]), 2),
            "expiry_days_remaining": int(row["expiry_days_remaining"]),
            **analysis,
        })

    # High risk items ko upar sort karo
    risk_order = {"High": 0, "Medium": 1, "Low": 2}
    items.sort(key=lambda x: (risk_order[x["risk_level"]], x["expiry_days_remaining"]))

    return jsonify({
        "kpis": {
            "total_items_checked": len(items),
            "high_risk_count": high_risk_count,
            "total_potential_loss": round(total_loss, 2),
            "total_recoverable_savings": round(total_recoverable, 2),
        },
        "metadata": {
            "total_records": len(df),
            "records_reviewed": len(items),
            "date_from": df["date"].min().strftime("%Y-%m-%d"),
            "date_to": df["date"].max().strftime("%Y-%m-%d"),
            "countries": sorted(df["country"].dropna().astype(str).unique().tolist()),
            "regions": sorted(df["region"].dropna().astype(str).unique().tolist()),
            "categories": sorted(df["category"].dropna().astype(str).unique().tolist()),
            "medicines": sorted(df["medicine"].dropna().astype(str).unique().tolist()),
        },
        "items": items,
    })


@app.errorhandler(413)
def upload_too_large(_error):
    return jsonify({"error": "CSV file is too large. Maximum file size is 5 MB."}), 413


@app.route("/api/upload-csv", methods=["POST"])
def upload_csv():
    if "file" not in request.files:
        return jsonify({"error": "Choose a CSV file to upload."}), 400

    uploaded_file = request.files["file"]
    if not uploaded_file.filename:
        return jsonify({"error": "Choose a CSV file to upload."}), 400
    if not uploaded_file.filename.lower().endswith(".csv"):
        return jsonify({"error": "Please upload a .csv file."}), 400

    try:
        user_df = pd.read_csv(uploaded_file)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError):
        return jsonify({"error": "Could not read this CSV. Check its format and UTF-8 encoding."}), 400

    normalized_columns = [str(column).strip().lower() for column in user_df.columns]
    if len(normalized_columns) != len(set(normalized_columns)):
        return jsonify({"error": "CSV contains duplicate column names."}), 400
    user_df.columns = normalized_columns

    missing_columns = [
        column for column in UPLOAD_REQUIRED_COLUMNS if column not in user_df.columns
    ]
    if missing_columns:
        return jsonify({
            "error": f"Missing required columns: {', '.join(missing_columns)}."
        }), 400
    if user_df.empty:
        return jsonify({"error": "CSV must contain at least one medicine row."}), 400
    if len(user_df) > MAX_UPLOAD_ROWS:
        return jsonify({
            "error": f"CSV has too many rows. Maximum is {MAX_UPLOAD_ROWS}."
        }), 400

    user_df["medicine"] = user_df["medicine"].astype("string").str.strip()
    invalid_medicine_rows = user_df.index[user_df["medicine"].isna() | user_df["medicine"].eq("")].tolist()
    if invalid_medicine_rows:
        rows = ", ".join(str(index + 2) for index in invalid_medicine_rows[:10])
        return jsonify({
            "error": f"Medicine name is required. Check CSV row(s): {rows}."
        }), 400

    numeric_columns = ["stock_level", "unit_price", "expiry_days_remaining"]
    for column in numeric_columns:
        user_df[column] = pd.to_numeric(user_df[column], errors="coerce")
        invalid_values = user_df[column].isna() | ~np.isfinite(user_df[column])
        if invalid_values.any():
            rows = ", ".join(str(index + 2) for index in user_df.index[invalid_values][:10])
            return jsonify({
                "error": f"{column} must contain valid numbers. Check CSV row(s): {rows}."
            }), 400
        if (user_df[column] < 0).any():
            rows = ", ".join(str(index + 2) for index in user_df.index[user_df[column] < 0][:10])
            return jsonify({
                "error": f"{column} cannot be negative. Check CSV row(s): {rows}."
            }), 400

    for column in ["stock_level", "expiry_days_remaining"]:
        fractional_values = user_df[column] % 1 != 0
        if fractional_values.any():
            rows = ", ".join(str(index + 2) for index in user_df.index[fractional_values][:10])
            return jsonify({
                "error": f"{column} must use whole numbers. Check CSV row(s): {rows}."
            }), 400
        user_df[column] = user_df[column].astype(int)

    if "category" not in user_df.columns:
        user_df["category"] = "Unknown"
    else:
        user_df["category"] = user_df["category"].astype("string").str.strip()
        user_df["category"] = user_df["category"].fillna("").replace("", "Unknown")
    if "batch_no" in user_df.columns:
        user_df["batch_no"] = user_df["batch_no"].fillna("").astype(str).str.strip()

    today = pd.Timestamp.now()
    user_df["year"] = today.year
    user_df["month"] = today.month
    user_df["day"] = today.day
    user_df["day_of_week"] = today.day_of_week
    user_df["is_weekend"] = int(today.day_of_week in [5, 6])
    user_df["region"] = "South Asia"
    user_df["country"] = "India"
    user_df["age_group"] = "26-45"
    user_df["covid_flag"] = 0

    warnings = [
        "Demand is a baseline estimate from the bundled model, not a forecast trained on this store's sales history."
    ]
    unknown_values = {}
    for column, encoder in encoders.items():
        values = user_df[column].astype(str)
        unknown = sorted(set(values) - set(encoder.classes_))
        if unknown:
            unknown_values[column] = unknown
        user_df[column + "_enc"] = values.map(
            lambda value: encoder.transform([value])[0] if value in encoder.classes_ else 0
        )

    if unknown_values:
        unknown_details = "; ".join(
            f"{column}: {', '.join(values[:5])}"
            for column, values in unknown_values.items()
        )
        warnings.append(
            "Some uploaded categories or medicine names are not in model training labels "
            f"and make their demand estimates less reliable ({unknown_details})."
        )
    if "category" not in normalized_columns:
        warnings.append(
            "Category was not provided; the model used an unknown-category fallback."
        )

    user_df["predicted_demand"] = np.maximum(
        0, np.round(model.predict(user_df[feature_cols]))
    ).astype(int)

    items = []
    total_loss = 0.0
    total_recoverable = 0.0
    high_risk_count = 0
    for _, row in user_df.iterrows():
        analysis = analyze_expiry_risk(
            stock_level=int(row["stock_level"]),
            predicted_demand=int(row["predicted_demand"]),
            expiry_days=int(row["expiry_days_remaining"]),
            unit_price=float(row["unit_price"]),
        )
        total_loss += analysis["potential_loss"]
        total_recoverable += analysis["recoverable_savings"]
        if analysis["risk_level"] == "High":
            high_risk_count += 1

        item = {
            "medicine": str(row["medicine"]),
            "category": str(row["category"]),
            "stock_level": int(row["stock_level"]),
            "predicted_demand": int(row["predicted_demand"]),
            "unit_price": round(float(row["unit_price"]), 2),
            "expiry_days_remaining": int(row["expiry_days_remaining"]),
            **analysis,
        }
        if "batch_no" in user_df.columns:
            item["batch_no"] = str(row["batch_no"])
        items.append(item)

    risk_order = {"High": 0, "Medium": 1, "Low": 2}
    items.sort(key=lambda item: (risk_order[item["risk_level"]], item["expiry_days_remaining"]))

    return jsonify({
        "kpis": {
            "total_items_checked": len(items),
            "high_risk_count": high_risk_count,
            "total_potential_loss": round(total_loss, 2),
            "total_recoverable_savings": round(total_recoverable, 2),
        },
        "metadata": {
            "source": "uploaded_csv",
            "total_records": len(items),
            "records_reviewed": len(items),
            "warnings": warnings,
        },
        "items": items,
    })


@app.route("/api/predict", methods=["POST"])
def predict_single():
    data = request.get_json()

    def safe_encode(col, val):
        le = encoders[col]
        val_str = str(val)
        return int(le.transform([val_str])[0]) if val_str in le.classes_ else 0

    row = pd.DataFrame([{
        "year": int(data.get("year", 2026)),
        "month": int(data.get("month", 12)),
        "day": int(data.get("day", 29)),
        "day_of_week": int(data.get("day_of_week", 1)),
        "is_weekend": int(data.get("is_weekend", 0)),
        "region_enc": safe_encode("region", data.get("region", "South Asia")),
        "country_enc": safe_encode("country", data.get("country", "India")),
        "category_enc": safe_encode("category", data.get("category", "Antibiotic")),
        "medicine_enc": safe_encode("medicine", data.get("medicine", "Azithromycin")),
        "age_group_enc": safe_encode("age_group", data.get("age_group", "26-45")),
        "unit_price": float(data.get("unit_price", 50.0)),
        "stock_level": int(data.get("stock_level", 1000)),
        "expiry_days_remaining": int(data.get("expiry_days_remaining", 90)),
        "covid_flag": int(data.get("covid_flag", 0)),
    }])

    pred_demand = int(max(0, round(model.predict(row[feature_cols])[0])))
    analysis = analyze_expiry_risk(
        stock_level=int(data.get("stock_level", 1000)),
        predicted_demand=pred_demand,
        expiry_days=int(data.get("expiry_days_remaining", 90)),
        unit_price=float(data.get("unit_price", 50.0)),
    )

    return jsonify({
        "medicine": data.get("medicine", "Azithromycin"),
        "predicted_demand": pred_demand,
        **analysis,
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000)