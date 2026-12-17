# TrueMark — Branded Product Authentication

Complete Django application for registering branded products, generating QR-linked SHA-256 identities,
tracking ownership, recording tamper-evident lifecycle events, and publicly verifying authenticity.

## Included workflows

- Account registration for manufacturers, distributors, retailers, and customers
- Manufacturer-only brand and product registration
- Unique SHA-256 product identity and downloadable QR label
- Public genuine/fake verification with scan history
- Authorized ownership transfer between registered accounts
- Manufacturer product revocation
- Role-aware dashboard and Django administration
- REST API for authenticated integrations
- PostgreSQL production configuration with SQLite fallback for quick local use
- Docker deployment and automated workflow/permission tests

## Fastest local start

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open <http://127.0.0.1:8000/>.

### Testing QR codes from a phone

Connect the computer and phone to the same Wi-Fi network, then start Django on
the network interface and configure the computer's current IPv4 address:

```powershell
$env:DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1,192.168.1.4'
$env:PUBLIC_BASE_URL='http://192.168.1.4:8000'
python manage.py runserver 0.0.0.0:8000
```

Open `http://192.168.1.4:8000/` on the phone. Replace `192.168.1.4` if
`ipconfig` shows a different Wi-Fi IPv4 address. QR codes downloaded after this
configuration will contain the phone-accessible address. Windows Firewall may
prompt you to allow Python on private networks.

Demo accounts created by `seed_demo`:

| Role | Username | Password |
|---|---|---|
| Manufacturer | `manufacturer` | `Demo@12345` |
| Customer | `customer` | `Demo@12345` |

The command also prints a demonstration product ID and security hash for testing the public verifier.
It is idempotent and can be run more than once.

## Fresh Python setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

When `DATABASE_URL` is absent, Django uses local SQLite automatically.

## PostgreSQL with Docker

Run the entire application and PostgreSQL:

```powershell
docker compose up --build
docker compose exec web python manage.py seed_demo
```

For PostgreSQL with a locally running Django process, start only the database and set the environment:

```powershell
docker compose up -d database
$env:DATABASE_URL='postgresql://branded_app:branded_app@localhost:5432/branded_app'
python manage.py migrate
python manage.py runserver
```

## Important URLs

- `/` — public verification homepage
- `/register/` and `/login/` — accounts
- `/dashboard/` — product workspace
- `/admin/` — Django administrator
- `/api/brands/` and `/api/products/` — REST API
- `/api/verify/{product-id}/?hash={security-hash}` — JSON verification endpoint

## Verification architecture

`LedgerEntry` provides a tamper-evident hash chain for the working prototype. It is deliberately not
described as a decentralized blockchain. In Phase 2, its write operations can be replaced behind the
service layer by Hyperledger Fabric gateway calls and chaincode without replacing the Django UI,
accounts, PostgreSQL read model, or public verification experience.

## Quality checks

```powershell
python manage.py check
python manage.py test
```
