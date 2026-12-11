# ReCellx · Phase 1 handover

## Run locally

From PowerShell in this folder:

```powershell
python -m pip install -r requirements.txt
python server.py
```

The server binds only to 127.0.0.1:8764. On first start it migrates the database and seeds eight labelled demonstration units. Subsequent starts preserve data. The existing file previews redirect here. Open the [store](http://127.0.0.1:8764/), [catalog](http://127.0.0.1:8764/catalog/), [sample listing](http://127.0.0.1:8764/phones/AR-101/), [account](http://127.0.0.1:8764/account/), [trade-in page](http://127.0.0.1:8764/sell) or [owner desk](http://127.0.0.1:8764/admin/).

## Owner access

```powershell
python manage.py createsuperuser
```

Enter the owner username, email and password at the interactive prompts. There are no bundled credentials or public owner-registration form. If needed, the machine owner can run `python manage.py changepassword USERNAME`.

In the owner desk, **Devices** manages individual inventory IDs. Save a draft first, then add at least two photos, enter condition and pricing, and enable **Published**. Use a new ID for another handset of the same model. A reserved unit cannot be checked out. Purchased units retain their order history. **Orders** shows demo revenue and lets staff update tracking status. **Users**, **Subscriptions**, **Reviews** and **Store settings** manage customers, interests, reviews, banner text and the business support number. Select rows and use the export action on the devices or users list for CSV. The support number uses country code and digits. Publish only reviews you have permission to display.

## Requirements and verification

| Brief | Implemented and checked | Boundary |
|---|---|---|
| 1. Business | One physical phone per unique ID. Checked last-unit checkout from two signed-in browsers and from two concurrent database connections. | No promised restock dates. |
| 2. Design | Existing dark charging deck, rotating handset showcase, responsive layout and handset guide retained. Checked Chromium at 390, 768 and 1440 px. Catalog and product pages render HTML on the server. | Viewport emulation, not physical-device profiling. |
| 3. Homepage | Hero, latest arrivals, available stock, featured deals, brand links, recently sold, buyer information, reviews, FAQ, alert preferences, support and footer. Banner and featured units are owner-managed. | Reviews and WhatsApp show an honest empty state until configured. |
| 4. Product data | RAM, storage, colour, original and selling prices, calculated discount, health, grade, age, warranty, bill, accessories, repairs, wear, photos, quantity and state. Checked multiple admin uploads, conversion to WebP and public gallery. | Demo values and illustrative model images require replacement with actual unit information. |
| 5. Inventory | Available, reserved and sold records persist in SQLite. A transaction checks availability, records all lines and marks units sold together. An idempotency key binds retries to buyer and exact cart. Price changes require a fresh review. | Browser state polls every 2.5 seconds while visible. Server checkout checks immediately. |
| 6. Details | Stable per-unit URL, zoom, image selection, battery indicator, grades, price comparison, options, stock state, related units, support and similar-device preferences. | WhatsApp enquiry activates after the owner supplies a number. |
| 7. Customer | Registration, sign-in/out, editable profile, favourites, order history, owner-updated tracking and saved interests. Tested that another customer cannot see the buyer’s history. | Tracking reflects local demo order states, not courier events. |
| 8. Admin | Django staff permissions, device CRUD, image uploads, prices, condition, reservations, order/customer administration, preferences, banner, featured listings, reviews and exports. Tested anonymous and ordinary customer denial, uploads, deletion, exports, support/banner changes and order tracking. | Operator creates their own privileged account locally. |
| 9. Catalog | Model, brand and unit search; price bounds, storage, minimum battery, grade, colour and availability; sort by price or latest; no-match state. Tested combined filtering. | Search covers published inventory. |
| 10. Subscriptions | Explicit unchecked consent, name, email, international WhatsApp number, brands, models, budgets, channel selections and unsubscribe confirmation. Tested browser consent and withdrawal. | Phase 1 stores preferences. Contact ownership and push-device enrolment still require provider integration. |
| 11. Automation preparation | Publication creates a stock event. Matching uses consent, brand, model, budget and enabled channel. Durable outbox rows contain unit link, photo, price, condition and battery. Database uniqueness suppresses duplicate handling of an event per subscriber/channel. Attempts, status, template reference, provider ID, errors and delivery time are modelled. | No provider credentials, outbound worker or live sends. Before enabling delivery, recheck consent and eligibility at send time, use approved WhatsApp templates, verify contacts, collect push endpoints, configure absolute public URLs and process signed delivery callbacks. |
| 12. Stack | Django 5.2, server-rendered HTML, existing JavaScript, SQLite, Pillow and Waitress. Reused the previous Python-based local workflow. | SQLite suits this local, single-host deployment. Production scale and deployment were not load-tested. |
| 13. Full stack | ORM relationships and migrations, server validation, password hashing, session authentication, CSRF checks, role-based admin, allowlisted photo serving and local persistence. Tests run on an isolated database. | Local demonstration, not a public security or capacity certification. |

## Data and operation

The database and signing key live in `.runtime/`. Uploaded photographs live in `uploads/`. Previous trade-in requests remain in `store.sqlite3`. Legacy anonymous checkout receipts remain in that file; they cannot be attributed to new customer accounts. Back up all three locations and restrict filesystem access. SQLite files are not encrypted by the application.

Run `python manage.py test market --noinput` for regression checks and `python manage.py check` for Django configuration checks. The test suite uses its own database and temporary upload directory.

Before public launch, configure a persistent production secret, public hostname and HTTPS reverse proxy, secure cookies, backups and recovery, abuse monitoring, identity recovery, privacy/retention rules, approved inventory photos, actual warranty terms and real support contacts. All current purchases and pickup requests are demos. No money, shipping or external notifications are triggered.

