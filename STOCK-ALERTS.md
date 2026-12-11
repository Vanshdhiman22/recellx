# Stock alert automation

**Owner desk → Stock automation → Open stock alert automation.** Direct local URL: http://127.0.0.1:8764/admin/automation/. Customers manage consent and preferences at http://127.0.0.1:8764/preferences/. Use an owner account created with `python manage.py createsuperuser`. Staff need the delivery view permission, plus the change permission to operate the queue.

## Run locally

From this directory in PowerShell, use two processes:

```powershell
python server.py
```

```powershell
$env:APERTURE_ALERT_MODE = "demo"
python manage.py stockworker
```

The worker checks every five seconds. Use `python manage.py stockworker --once` for one batch. Starting a new stockworker after stopping the existing one is sufficient after reboot. The server and worker must use the same database, deployment secret and delivery mode. For unattended service across operating system restarts, configure a process supervisor for both.

## See it work without sending anything

1. In a customer account, save consent, a brand, a budget and one or more alert channels. For the WhatsApp preference enter a number in international format.
2. In Owner desk, save a draft device with two images, then publish it as available. Its brand, model and price must match the subscription.
3. Open Stock automation. The event shows its number of matched channel jobs. Expand a job for the recipient, device photo, condition, battery, selling price and direct listing URL.
4. In demo mode the worker records **simulated** without contacting providers. No test customers or mock deliveries are inserted into the operating store. Demo mode can preview browser alerts before enrolling a browser.

A new available publication or return to availability creates an event. Queued work is unique per event, subscriber and channel. The worker rechecks publication, consent, channel preference, account state, current brand/model/budget, and stock before sending. A new publication supersedes older queued notifications. Unsubscribe cancels pending jobs. A message already accepted by a provider cannot be recalled.

## Owner controls and tracking

Pause prevents new claims; it does not interrupt a network request already under way. Live and demo jobs retain their mode permanently. Live jobs without configuration are blocked and remain eligible for later processing. Demo workers never consume live jobs. The dashboard shows the latest heartbeat, worker mode, configuration gaps, counts, recent events and up to 100 recent recipient previews.

Queued → processing → accepted means the provider accepted the request. Signed delivery callbacks can advance accepted email and WhatsApp messages to delivered. Push reports push-service acceptance only. A 429 schedules a bounded backoff; repeated rate limits stop after five attempts. Terminal failures can be retried by an owner. For a timeout, process crash or ambiguous provider failure the worker marks **review** and skips automatic replay. Check provider logs before marking accepted, confirming unsent and requeuing, or closing. Callback events with missing/unknown references do not modify deliveries.

## Provider setup for a future authorised live deployment

Keep credentials in environment variables or a secret manager; never put them in inventory, screenshots or templates. Use a publicly reachable HTTPS site for images, listing and unsubscribe links. Verify recipients and channel opt-ins before operating live. Leave both processes in demo mode until the business has authorised external delivery. Mode changes affect newly enqueued jobs; simulated history is never replayed automatically.

| Channel | Environment and setup |
|---|---|
| All | Configure `APERTURE_PUBLIC_ORIGIN` as the canonical public HTTPS origin and `APERTURE_ALERT_MODE=live` on the web server and worker. Configure public allowed hosts, TLS and secure cookies when deploying Django. |
| Email | Verify the sender domain in Resend. Set `ALERT_EMAIL_FROM` and `ALERT_RESEND_KEY`. Emails include HTML, plain text, product link and unsubscribe link. Configure delivery/failure webhooks to `/integrations/email/status/` and set `ALERT_RESEND_WEBHOOK_SECRET` to verify Svix signatures. |
| WhatsApp | Use WhatsApp Business Cloud API. Set `ALERT_META_TOKEN`, `ALERT_META_PHONE_ID`, `ALERT_META_VERSION`, `ALERT_META_TEMPLATE`, and `ALERT_META_LANGUAGE`. The Meta-approved stock template must have an image header, four ordered body parameters (model, INR price, battery percentage, grade), and one URL button with fixed prefix `https://your-store/phones/` and dynamic unit ID plus trailing slash. Configure the Meta callback at `/integrations/meta/status/` with `ALERT_META_VERIFY_TOKEN` and `ALERT_META_APP_SECRET`. |
| Web push | Install Node.js and run `npm ci --prefix push-adapter`. Generate a VAPID pair in a private setup environment. Set `ALERT_VAPID_PUBLIC`, `ALERT_VAPID_PRIVATE`, and `ALERT_VAPID_SUBJECT` (operator mailto). After saving consent and push preference, the subscriber selects **Enable this browser** and grants browser permission. One current browser endpoint per account; enrolling another replaces it. Public deployment requires HTTPS. Supported endpoints include Google FCM, Mozilla, Apple and Windows Push. |

Public share links and enrollment require the site to be deployed under its real origin; the existing localhost service is for local demos. The adapters and callback handlers have local transport tests, not provider-account certification. No provider keys or live delivery were used for verification. Provider callbacks that arrive before their reference has been committed may require reconciliation in provider logs. Future operations should back up the DB and monitor worker heartbeat, blocked jobs and review outcomes.

Run `python manage.py test market --noinput` for storefront and automation regression tests.

