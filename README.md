# BuildSense

**Build Smarter. Invest Better.** One platform, six roles, shared workflows.

Django 6 + Django REST Framework API, React (Vite) web app, SQLite or PostgreSQL.

## Run it

```bash
./start.sh
```

Then open http://localhost:5173 (Vite prints another port if that one is busy).
Needs Python 3.12+ and Node 20.19+.

Manual start, in two terminals:

```bash
# API
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate && python manage.py seed_demo
python manage.py runserver

# Web
cd frontend && npm install && npm run dev
```

### Demo accounts

Password for all: `BuildSense@123` (local demo only; `seed_demo` refuses to run with DEBUG off).

| Role | Email |
|---|---|
| Admin | admin@buildsense.demo |
| Buyer | buyer@buildsense.demo, buyer2@buildsense.demo |
| Seller | seller@buildsense.demo |
| Broker | broker@buildsense.demo |
| Architect | architect@buildsense.demo |
| Construction company | builder@buildsense.demo, builder2@buildsense.demo |
| Unverified architect (for admin review) | newarchitect@buildsense.demo |

Django admin: http://localhost:8000/admin/ (sign in with the admin account).

## Workflows

**Buying:** seller lists (optionally with a broker) → admin approves → buyer searches, saves,
enquires, books a visit → buyer offers → seller/broker accepts → payments recorded and confirmed →
sale completed → broker commission raised.

**Building:** buyer submits a request (optionally linked to a seller's plot) → architect accepts and
submits a design with a material estimate → buyer approves or asks for changes → invited companies
quote → buyer accepts one → project created → progress updates, expenses, milestone payments →
completion.

**Brokers** can recommend a property or provider to buyers who have contacted them.

## Who can see what

Enforced by the API, not just hidden in the UI.

| Record | Visible to |
|---|---|
| Listing not yet approved | its seller, its broker, admin |
| Enquiry, visit, offer | the buyer, that property's seller and broker, admin |
| Construction request | the buyer, the invited architect, the invited companies, admin |
| Design | buyer, its architect, invited companies (approved version only), admin |
| Quotation | the buyer, the company that sent it, admin |
| Project | buyer, company, architect (no money figures), admin |
| Expenses | the construction company, admin |
| Payment | payer, receiver, admin |

Messaging follows the role matrix in section 5 of the requirements; admin can message everyone.
Only admin-verified professionals appear in the directory or can be invited.

## Database

SQLite by default. For PostgreSQL, copy `backend/.env.example` to `backend/.env` and set
`DATABASE_URL`, then run `python manage.py migrate`.

Apps and main tables:

- `accounts`: User (role, profile, verification)
- `properties`: Property, PropertyImage, SavedProperty, Enquiry, SiteVisit, Offer, Commission, Referral
- `construction`: ConstructionRequest, Design, MaterialEstimate, Quotation, Project, ProgressUpdate, Expense
- `payments`: Payment
- `communication`: Notification, Thread, Message, ActivityLog

## API

Base path `/api/`. Authenticate with `Authorization: Token <token>`.

| Area | Endpoints |
|---|---|
| Auth | `auth/register`, `auth/login`, `auth/logout`, `auth/me`, `auth/change-password` |
| Property | `properties` (+ `approve`, `reject`, `feature`, `archive`, `images`, `save`), `enquiries` (+ `respond`), `visits` (+ `confirm`, `reschedule`, `complete`, `cancel`, `feedback`), `offers` (+ `accept`, `reject`, `withdraw`, `complete`), `commissions` (+ `mark_paid`), `referrals` |
| Construction | `construction-requests` (+ `invite_architect`, `invite_companies`, `respond_architect`, `cancel`), `designs` (+ `upload`, `approve`, `request_revision`), `quotations` (+ `accept`, `reject`, `withdraw`), `projects` (+ `updates`), `expenses` (+ `summary`) |
| Money | `payments` (+ `pay`, `confirm`, `dispute`, `cancel`) |
| Other | `dashboard`, `directory`, `notifications`, `threads`, `admin/users`, `admin/activity`, `health` |

## Tests

```bash
cd backend && .venv/bin/python manage.py test tests
```

## Not included yet

- **Online payments.** BuildSense records payments and confirmations; no gateway is connected.
- **Deployment.** For production set `DJANGO_DEBUG=false`, a secret key and allowed hosts, run behind
  a WSGI server (e.g. gunicorn), and serve `staticfiles/`, `media/` and `frontend/dist/` from a web
  server or object storage.
- **Private file storage.** Uploaded floor plans, receipts and photos have random, unguessable URLs,
  but anyone given a link can open it.
- **Password reset and email verification.** Email prints to the console by default.

## Design, photos and analytics

- The landing page is `frontend/src/pages/home.jsx`; the app shell and components follow Apple-style motion, materials and accessibility preferences (`styles.css`).
- The admin dashboard is driven by `GET /api/admin/analytics/?months=12` (admin only).
- `seed_demo` also creates a year of fictional history so the charts have something to show, and attaches representative stock photos. See `PHOTO_CREDITS.md` for authors and licences.

## Admin team

Super admins create admin logins on **Team** (`/app/admin/team`) with a temporary password and page-level permissions. The API enforces them (`backend/buildsense/admin_access.py`); a new endpoint is closed to limited admins until it is listed there. Accounts made with `createsuperuser` have full access.
