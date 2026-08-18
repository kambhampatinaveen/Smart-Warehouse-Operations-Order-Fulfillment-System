# Smart Warehouse Operations & Order Fulfillment System

A hackathon-ready Flask + SQLite warehouse workflow application.

## Workflow
Order Created → Priority Determined → Inventory Checked → Stock Allocated → Picking → Packing → Quality Check → Dispatch → Inventory Updated

## Smart decisions
- Priority scoring: Urgent 100, High 75, Normal 50, Low 25.
- Picking queue automatically sorts by priority.
- Stock allocation uses available quantity and supports partial allocation.
- Low/out-of-stock products produce reorder recommendations.
- Dispatch reduces physical stock and reserved stock.
- Exceptions support damaged, missing and wrong-item handling.
- Dashboard shows operational metrics and order status analytics.

## Run
```bash
python -m venv venv
# Windows
venv\\Scripts\\activate
# macOS/Linux
source venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

The SQLite database `warehouse.db` is created and seeded automatically on first run.

## GitHub + Render deployment

This repository is prepared for GitHub and Render deployment.

### 1. Push to GitHub

```bash
git init
git add .
git commit -m "Prepare Smart Warehouse for deployment"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPOSITORY>.git
git push -u origin main
```

Do not commit `.env`, virtual environments, Python cache files, or the local SQLite database.

### 2. Deploy on Render

**Option A — Blueprint (recommended):**
1. Push the project to GitHub.
2. In Render, choose **New → Blueprint**.
3. Select the GitHub repository.
4. Render reads `render.yaml`.
5. Deploy the service.

**Option B — Manual Web Service:**
- Runtime: `Python`
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn --workers 1 --threads 4 --timeout 120 app:app`
- Add `SECRET_KEY` as an environment variable. Render can generate a secure value.

### Database note

The application uses SQLite and automatically creates/seeds `warehouse.db` when it is missing. Render's default filesystem is ephemeral, so database changes can be lost when the service is redeployed or restarted. For a hackathon/demo this is acceptable. For production data, attach a Render persistent disk or migrate the database to PostgreSQL without changing the frontend UI.
