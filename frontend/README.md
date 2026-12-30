# SupplyGuard Pharma

SupplyGuard is a pharmacy inventory decision-support prototype. Its XGBoost
model estimates medicine demand; stock and days-to-expiry rules then flag
possible excess stock and suggest actions such as markdowns or transfers.

## Run locally

1. Start the Flask API from `backend` with `python app.py` (port `5000`).
2. In `frontend`, run `npm install` once and then `npm run dev` (Vite).
3. Open the local URL printed by Vite.

The dashboard reads `/api/dashboard-summary` and `/api/upload-csv` from
`http://127.0.0.1:5000`.

## Upload a store inventory CSV

Use the **CSV template** link in the dashboard, fill one row per medicine
batch, then choose **Upload & Analyze**. Required columns:

| Column | Meaning |
| --- | --- |
| `medicine` | Medicine name |
| `stock_level` | Current quantity, as a whole number |
| `unit_price` | Price per matching stock unit, in rupees |
| `expiry_days_remaining` | Days until expiry, as a whole number |

`category` and `batch_no` are optional. Use the same quantity unit for stock
and price (for example, both per strip). The endpoint accepts UTF-8 CSV files
up to 5 MB and 5,000 rows. The uploaded file is analyzed in memory for the
request and is not written to disk by this demo.

The uploaded dashboard shows each row, a stock-vs-demand chart, and expiry
risk/action estimates. **High expiry risk** means expiry is within 120 days
and estimated excess stock is positive. Potential loss and recovery are
rule-based estimates using unit price and assumed markdown/transfer recovery
rates.

## Important limitations

The bundled CSV contains 177,990 rows dated 2020–2025, but the project does
not document their source or connect to live pharmacy/store inventory.
The XGBoost model was trained on that bundled dataset, not on the uploaded
store's own sales history. The inventory template has no sales-history or
forecast-horizon columns, so demand values for uploads are only baseline model
estimates; unrecognized medicine/category names make them less reliable.
Dashboard figures are not verified real-world losses or savings. The
reported training R² is a random holdout score and does not establish future
forecasting performance. Validate with time-ordered, store-specific sales and
actual batch-level inventory/expiry outcomes before using recommendations
operationally. Staff must check local rules and the actual batch before acting.
