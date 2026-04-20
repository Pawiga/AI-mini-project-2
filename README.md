# 🇹🇭 Thailand Construction Material Prices

A beautiful, offline-first dashboard for **1,205+ Thai construction materials** with built-in cost estimator and one-click export to PDF / Excel / CSV.

Data sourced from *บัญชีราคาค่าวัสดุและค่าแรงงาน ปี 2568* (SPB / OBEC 2025 reference).

![Dashboard](https://img.shields.io/badge/items-1%2C205-00d4ff) ![Offline](https://img.shields.io/badge/offline-ready-10b981) ![License](https://img.shields.io/badge/license-MIT-7c3aed)

---

## ✨ Features

- **1,205 materials** with code, name (EN + TH), category, unit, material cost, labor cost
- **💰 Cost estimator** — input project size (m²) and type, get material / labor / total + breakdown
- **📄 Export** to **PDF**, **Excel (.xls)**, or **CSV** — ready to send as a quote
- **🔎 Instant search** in English or Thai (cement, เหล็ก, rebar, A4018…)
- **📂 Filter** by 20+ work categories (structural, concrete, steel, electrical…)
- **⚡ 100% offline** — single HTML file, no build tools, no backend, no tracking
- **🎨 Premium design** — glassmorphism, Inter + JetBrains Mono, live ICT clock

---

## 🚀 Deploy to GitHub Pages (2 minutes)

The dashboard is a single `index.html` file with all data embedded — **no build step required**.

1. **Create a new repo on GitHub** (e.g., `thailand-construction-prices`).
2. **Upload everything in this folder** (drag-and-drop works, or `git push`).
3. Go to **Settings → Pages**.
4. Under *Source*, pick the **`main` branch** and the **`/ (root)`** folder.
5. Click **Save**. In ~30 seconds your site is live at:

   ```
   https://<your-username>.github.io/thailand-construction-prices/
   ```

That's it. Share the link — it works on any browser, phone or desktop.

### Optional: use a custom domain

Add a `CNAME` file with just your domain name (e.g., `prices.example.com`) and configure DNS as described in the GitHub Pages docs.

---

## 🖥️ Run locally

Just double-click `index.html`. It opens in your browser and loads instantly from embedded data.

---

## 🛠️ Optional: Python backend (live scraping)

The `backend/` folder contains an optional Python server that can pull live prices from Thai government sources (TPSO / MOC) and track history in SQLite.

```bash
cd backend
pip install -r requirements.txt
python app.py          # serves http://localhost:8787
```

To pull live prices on a schedule:

```bash
python app.py --scrape-only    # one-shot update, exits
```

Endpoints exposed:

| Endpoint             | Description                                 |
|----------------------|---------------------------------------------|
| `/api/materials`     | All materials (JSON)                        |
| `/api/categories`    | List of work categories                     |
| `/api/history?code=` | Price history for one material code         |
| `/api/refresh`       | Trigger a live scrape                       |
| `/api/stats`         | Totals + latest update timestamp            |

> The standalone `index.html` does **not** require this backend. Use the backend only if you want live updates and long-term price history.

---

## 📁 Repo layout

```
thailand-construction-prices/
├── index.html              ← the dashboard (open in any browser)
├── README.md
├── LICENSE                 ← MIT
├── .gitignore
├── .nojekyll               ← tells GitHub Pages to serve files as-is
└── backend/                ← optional Python server
    ├── app.py              ← HTTP server + SQLite + scraper
    ├── parse_pdf.py        ← one-off PDF → JSON extractor
    ├── translate.py        ← Thai→English glossary translator
    ├── materials_seed.json ← 1,205 materials (raw Thai)
    ├── materials_en.json   ← translated (EN aliases)
    └── requirements.txt
```

---

## 🙌 Credits

- *บัญชีราคาค่าวัสดุและค่าแรงงาน ปี 2568* — SPB / OBEC (designobec.blogspot.com)
- Bureau of Trade & Economic Indices — [index.tpso.go.th](https://index.tpso.go.th/construction-material-prices)
- Ministry of Commerce — [indexpr.moc.go.th](http://www.indexpr.moc.go.th/)

Built by Pawiga • Powered by plain HTML + Python.

---

## 📄 License

MIT — see [LICENSE](LICENSE). Price data remains the property of the respective Thai government sources and is included here for reference and educational use.
