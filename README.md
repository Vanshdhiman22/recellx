# ReCellX

ReCellX is a Django smartphone storefront for a shop in Santacruz East, Mumbai. Customers can browse individual new and refurbished phones, compare prices and condition, get a sell or exchange estimate, and request a store visit.

## Start on another computer

Install Git and Python 3.12. In Windows PowerShell, run:

```powershell
git clone https://github.com/Vanshdhiman22/recellx.git
cd recellx
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py
```

Open [the local storefront](http://127.0.0.1:8764/). The first start applies migrations and seeds labelled demo listings. Later starts reuse the local database. On macOS or Linux, use `python3.12 -m venv .venv` and `.venv/bin/python` in place of the Windows Python paths.

To use port 8925, set `$env:APERTURE_PORT = '8925'` before starting the server. For Django's auto-reloading development server, run `python manage.py migrate` and `python manage.py runserver 127.0.0.1:8925` with the virtual environment's Python.

## Main pages

| Route | Purpose |
| --- | --- |
| `/` | Model search, animated phone lineup, and photo-led Shop, Sell and Exchange cards. A first tap on a phone previews it and pauses the lineup. A second tap opens the unit's product page. |
| `/#choose-market` | Direct link to the Shop, Sell and Exchange cards. |
| `/new-phones/` and `/refurbished-phones/` | Separate searchable catalogs that open directly to listings and filters. |
| `/phones/<unit>/` and `/cart/` | Product photos, exact unit price, condition, inspection details, and demo purchase flow. |
| `/sell/`, `/buy/?intent=exchange#deals` and `/find-my-phone/` | Sell estimate, exchange browsing, and guided phone recommendations. |
| `/account/` and `/stock-alerts/` | Customer profile, wishlist and alert preferences. |
| `/admin/owner/` and `/admin/automation/` | Owner Desk and stock alert dashboard. |

## Owner setup and tests

Stop the local server or open another terminal in the repo. Use the same virtual environment's Python:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test market --noinput
```

Open [Owner Desk](http://127.0.0.1:8764/admin/owner/) with the account you created. Use it for unit inventory, photos and video, customer enquiries, orders, payment records and stock alerts. [Stock alert setup](STOCK-ALERTS.md) documents the worker, demo mode and provider configuration. The [Phase 1 handover](PHASE-1.md) is historical. This README describes the current storefront.

From another terminal, run `python manage.py stockworker` with `APERTURE_ALERT_MODE=demo` to simulate alerts. The web process and worker must use the same state directory, database and delivery mode.

## Where to make changes

- `templates/storefront.html`, `templates/phone_showcase.html`, and `templates/store_services.html` contain the homepage and collection layout.
- `market/static/market/phone-showcase.css` and `phone-showcase.js` control the homepage photo cards and animated lineup.
- `market/discovery.py`, `market/views.py`, `market/models.py`, and `market/migrations/` contain catalog, storefront and data logic.
- `images/` holds bundled demo and manufacturer visuals. Upload actual unit photos in Owner Desk for real inventory.
- `studio/` contains optional Next.js and showroom assets. With Node.js 20.9 or newer, run `npm ci --prefix studio`, `npm run build --prefix studio` and `npm run build:showroom --prefix studio` to generate the optional `/studio/` export and interactive showroom assets locally. The main Django storefront runs independently.

## Data and deployment

The repo contains source and seed data. The local databases, signing keys, uploads, and environment files are machine-specific and ignored by Git. A fresh clone starts with demo inventory. If the business needs to carry over actual records or uploads, transfer a private backup separately.

Local checkout confirms a demo order. A live reservation deposit needs its own payment configuration, and live alerts need provider credentials and an independently running worker. Keep these credentials in environment variables or the hosting provider's secret manager.

`vercel.json` and `pyproject.toml` define the Vercel Django entry point. With no `DATABASE_URL`, Vercel runs the public demo. For persistent hosting, configure the database, stable Django secret (`APERTURE_SECRET`), HTTPS hostname (`PUBLIC_HOST`), object storage for uploads, and a separate stock worker if using alerts. See `market/settings.py`, `requirements-production.txt`, and [Stock alert setup](STOCK-ALERTS.md) for the relevant settings.
