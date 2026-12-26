# Bill Bryson Library Seat Hunter

A static GitHub Pages dashboard for manually uploaded occupancy data. GitHub Actions builds the forecast JSON and deploys the site as an artifact. No weather API, scheduled collection, automatic Git pushes or server is required.

## Quick start on GitHub

1. Install Git for Windows and create a GitHub repository named `bbl-seat-hunter` on the `main` branch. Choose public for GitHub Free Pages if appropriate. Review the data before publishing.
2. Clone the repository to your computer using GitHub Desktop or `git clone YOUR_REPOSITORY_URL`.
3. Copy the contents of this project into the cloned folder, including the hidden `.github` folder. Commit and push the initial files to main using GitHub Desktop or Git.
4. On GitHub open **Settings → Pages → Build and deployment → Source → GitHub Actions**.
5. Open **Actions → Forecast and deploy → Run workflow** on main. Wait for the build and deploy jobs to succeed. The Pages settings show the website address.
6. The initial site works with the header-only CSV in prediction-only mode.

## Upload new observations manually

1. Collect data using your existing Windows collector. The default source is `Documents\SeatCollector\occupancy.csv`.
2. From the cloned repository run `powershell -ExecutionPolicy Bypass -File .\push_data.ps1`, or double-click **Upload CSV.cmd**.
3. Review the destination and type YES to copy, commit and push the CSV. Git may prompt for GitHub authentication. The script only commits the CSV. It requires a local main branch with origin configured.
4. To use another file, run `powershell -ExecutionPolicy Bypass -File .\push_data.ps1 -SourceCsv "C:\path\export.csv"`.
5. Check the Actions tab. A push changing the CSV starts a build and Pages deployment. You can also run the workflow manually. There is no scheduled workflow or background push.
6. Refresh the website after deployment. The data remains as old as the last upload. The displayed clock runs locally.

## Local development

Install Python 3.12, then from the repository root:

    python -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    .\.venv\Scripts\python scripts/train_and_predict.py
    .\.venv\Scripts\python -m http.server 8000 --directory site

Open http://localhost:8000 . Regenerate JSON after changing the CSV or calendar. Generated `site/data/` is ignored by Git and built again in Actions.

## Data and forecasts

CSV accepts observed_at_utc, observed_at or timestamp; wing_id; floor or floor_level; occupied or occupied_seats; capacity or capacity_seats. Free seats and ratio are derived. Naive timestamps are interpreted as UTC. Invalid rows and duplicate timestamp/wing records are skipped or deduplicated. Future observations are excluded.

The model uses local time, weekday, term and indicative exam features and wing identity. It uses chronological validation and quantile gradient boosting plus a saturation classifier. It needs at least 14 days of history and both saturation classes. Otherwise it generates illustrative seasonal baseline curves and labels the mode cold_start or prediction_only. These priors are assumptions, not measured library hours.

Near forecasts use 15-minute points for 48 hours. Daily projections sample eight local hours across the academic year. Aggregate forecasts are capacity-weighted averages of wing estimates. Averaged quantiles and risks are descriptive proxies, not calibrated whole-building probabilities. Long-range projections and past gap estimates should be treated cautiously.

Term dates in calendar.json follow https://www.durham.ac.uk/academic-dates/ for 2026–2029. Exam windows are explicitly indicative placeholders. Replace them with verified dates before interpreting overlays or forecasts. No 24/7 or bank holiday overlays are included.

Actual history is aggregated by scope at quarter-hour, hourly, six-hour and daily resolutions. The chart supports Week, Month, Term and Year, area selection, calendar toggles, tooltips and a London clock. Missing actual data is never filled with invented actuals.

## Privacy and operations

GitHub Pages is generally public. A public repository also exposes uploaded CSV history. Confirm Durham permits collection and republication before uploading. Do not upload secrets. Large CSV files increase repository history size. For large datasets, consider a separate storage strategy.

Workflow permissions are limited to contents read, Pages write and OIDC token issuance. Generated files are deployed using Pages artifacts and are never committed by the workflow. No weather integration or scheduled jobs are present.
