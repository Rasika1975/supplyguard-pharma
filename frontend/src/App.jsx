import { useEffect, useState } from "react";
import axios from "axios";
import {
  AlertTriangle,
  Activity,
  FileDown,
  IndianRupee,
  Package,
  RefreshCw,
  ShieldCheck,
  Upload,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import "./App.css";

const API_BASE = "https://supplyguard-pharma.onrender.com";

function formatNumber(value) {
  return Number(value || 0).toLocaleString("en-IN");
}

function formatCurrency(value) {
  return `₹${Number(value || 0).toLocaleString("en-IN", {
    maximumFractionDigits: 0,
  })}`;
}

export default function App() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshKey, setRefreshKey] = useState(0);
  const [dashboardError, setDashboardError] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [datasetMode, setDatasetMode] = useState("demo");
  const [uploadedFileName, setUploadedFileName] = useState("");

  useEffect(() => {
    let cancelled = false;

    axios
      .get(`${API_BASE}/api/dashboard-summary`)
      .then((response) => {
        if (!cancelled) {
          setData(response.data);
          setDatasetMode("demo");
          setUploadedFileName("");
          setDashboardError("");
        }
      })
      .catch(() => {
        if (!cancelled) {
          setDashboardError(
            "Could not load demo data. Check that the backend is running, then retry."
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  const handleFileUpload = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    setUploadError("");
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setUploadError("Please choose a .csv file.");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    setUploading(true);
    try {
      const response = await axios.post(
        `${API_BASE}/api/upload-csv`,
        formData,
        { timeout: 30000 }
      );
      setData(response.data);
      setDatasetMode("upload");
      setUploadedFileName(file.name);
      setDashboardError("");
    } catch (error) {
      setUploadError(
        error.response?.data?.error ||
          "CSV upload failed. Check that the backend is running and try again."
      );
    } finally {
      setUploading(false);
    }
  };

  const loadDemoData = () => {
    setLoading(true);
    setDashboardError("");
    setUploadError("");
    setRefreshKey((current) => current + 1);
  };

  const chartData = data?.items?.slice(0, 10) || [];

  return (
    <main className="app-shell">
      <div className="dashboard">
        <header className="page-header">
          <div className="brand">
            <div className="brand-icon"><ShieldCheck size={25} /></div>
            <div>
              <p className="eyebrow">PHARMACY INVENTORY INTELLIGENCE</p>
              <h1>SupplyGuard Pharma</h1>
              <p className="page-subtitle">
                Upload your store stock list to review expiry and overstock risks.
              </p>
            </div>
          </div>
          <div className="header-actions">
            <a className="template-link" href="/store_inventory_template.csv" download>
              <FileDown size={16} /> CSV template
            </a>
            <label className={`upload-button${uploading ? " disabled" : ""}`}>
              <Upload size={16} />
              {uploading ? "Uploading…" : "Upload & Analyze"}
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={handleFileUpload}
                disabled={uploading}
                aria-label="Upload store inventory CSV"
              />
            </label>
            {datasetMode === "upload" && (
              <button className="secondary-button" type="button" onClick={loadDemoData}>
                View demo
              </button>
            )}
          </div>
        </header>

        <section className={`data-note ${datasetMode}`} aria-label="Dataset information">
          <div>
            <strong>
              {datasetMode === "upload"
                ? `Store file analyzed${uploadedFileName ? `: ${uploadedFileName}` : ""}`
                : "Demo data"}
            </strong>
            <span>
              {datasetMode === "upload"
                ? ` ${formatNumber(data?.metadata?.records_reviewed)} medicine rows analyzed`
                : ` ${formatNumber(data?.metadata?.total_records)} bundled historical records · ${data?.metadata?.date_from || "—"} to ${data?.metadata?.date_to || "—"} · showing up to ${data?.metadata?.records_reviewed ?? 25}`}
            </span>
          </div>
          <p>
            {datasetMode === "upload"
              ? "The CSV is processed for this request and is not saved by this demo. Demand is a baseline from the bundled model, not learned from your store's sales. Verify stock, expiry, and all suggested actions."
              : "Demo figures are estimates from the bundled project CSV, not live pharmacy inventory or confirmed savings. Upload your own CSV to analyze a store list."}
          </p>
        </section>

        {uploadError && <div className="error-banner" role="alert">{uploadError}</div>}

        {dashboardError && (
          <div className="error-banner" role="alert">
            <span>{dashboardError}</span>
            <button type="button" onClick={loadDemoData}>
              <RefreshCw size={15} /> Retry
            </button>
          </div>
        )}

        {loading ? (
          <div className="loading-state" role="status">Loading dashboard data…</div>
        ) : data ? (
          <>
            <section className="kpi-grid" aria-label="Dashboard summary">
              <KpiCard
                icon={<Package size={20} />}
                tone="blue"
                label="Medicine rows analyzed"
                value={formatNumber(data.kpis.total_items_checked)}
                detail={datasetMode === "upload" ? "Rows in your uploaded CSV" : "Latest rows from demo data"}
              />
              <KpiCard
                icon={<AlertTriangle size={20} />}
                tone="red"
                label="High expiry risk"
                value={formatNumber(data.kpis.high_risk_count)}
                detail="Expiry ≤120 days and estimated excess stock"
              />
              <KpiCard
                icon={<Activity size={20} />}
                tone="amber"
                label="Estimated value at risk"
                value={formatCurrency(data.kpis.total_potential_loss)}
                detail="Estimated excess units × unit price"
              />
              <KpiCard
                icon={<IndianRupee size={20} />}
                tone="green"
                label="Potential recovery"
                value={formatCurrency(data.kpis.total_recoverable_savings)}
                detail="Rule-based estimate after suggested actions"
              />
            </section>

            {data.metadata?.warnings?.map((warning) => (
              <div className="warning-banner" role="note" key={warning}>{warning}</div>
            ))}

            <section className="panel chart-panel">
              <div className="section-heading">
                <div>
                  <h2>Stock vs predicted demand</h2>
                  <p>First 10 medicine rows · compare stock with the model baseline</p>
                </div>
              </div>
              {chartData.length ? (
                <div className="chart-wrap">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{ top: 8, right: 8, left: -16, bottom: 8 }}>
                      <CartesianGrid stroke="#e9eef4" vertical={false} />
                      <XAxis
                        dataKey="medicine"
                        tick={{ fontSize: 11, fill: "#64748b" }}
                        interval={0}
                        angle={-18}
                        textAnchor="end"
                        height={58}
                      />
                      <YAxis tick={{ fontSize: 11, fill: "#64748b" }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="stock_level" name="Current stock" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="predicted_demand" name="Baseline demand estimate" fill="#0f766e" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : <p className="empty-state">No medicine rows to display.</p>}
              <p className="chart-explainer">
                A much taller stock bar than demand can indicate possible
                overstock. The demand estimate is not calibrated to this
                store&apos;s sales. Check actual sales and batch expiry before acting.
              </p>
            </section>

            <section className="panel table-panel">
              <div className="section-heading">
                <div>
                  <h2>Expiry risk &amp; suggested action</h2>
                  <p>Rows with the highest estimated expiry risk appear first.</p>
                </div>
                <span className="record-count">{formatNumber(data.items.length)} rows</span>
              </div>
              {data.items.length ? (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Medicine / category</th>
                        {data.items.some((item) => item.batch_no) && <th>Batch</th>}
                        <th>Stock</th>
                        <th>Baseline demand</th>
                        <th>Expiry</th>
                        <th>Risk</th>
                        <th>Suggested action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.items.map((item, index) => (
                        <tr key={`${item.batch_no || item.medicine}-${index}`}>
                          <td>
                            <strong>{item.medicine}</strong>
                            <span className="cell-secondary">
                              {(item.category || "General").replaceAll("_", " ")}
                            </span>
                          </td>
                          {data.items.some((row) => row.batch_no) && <td>{item.batch_no || "—"}</td>}
                          <td>{formatNumber(item.stock_level)}</td>
                          <td>{formatNumber(item.predicted_demand)}</td>
                          <td>{item.expiry_days_remaining} days</td>
                          <td><RiskBadge level={item.risk_level} /></td>
                          <td className="action-cell">{item.suggested_action}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <p className="empty-state">No medicine rows to display.</p>}
            </section>
          </>
        ) : null}
      </div>
    </main>
  );
}

function KpiCard({ icon, tone, label, value, detail }) {
  return (
    <article className="kpi-card">
      <div className={`kpi-icon ${tone}`}>{icon}</div>
      <div className="kpi-copy">
        <span className="kpi-label">{label}</span>
        <strong className="kpi-value">{value}</strong>
        <span className="kpi-detail">{detail}</span>
      </div>
    </article>
  );
}

function RiskBadge({ level }) {
  return <span className={`risk-badge ${(level || "Low").toLowerCase()}`}>{level}</span>;
}
