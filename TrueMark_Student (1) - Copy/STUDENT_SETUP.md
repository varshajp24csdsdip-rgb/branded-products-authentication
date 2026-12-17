# TrueMark - Student Setup

## Included

- Django source code
- SQLite database with 8 demo products
- Product QR generation and scanning
- Python dependency list

## Windows setup

Open PowerShell inside the extracted project folder and run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open <http://127.0.0.1:8000/> on the computer.

Demo login:

- Username: `manufacturer`
- Password: `Demo@12345`

## Open from a phone and test QR codes

The computer and phone must be connected to the same Wi-Fi. Find the computer's
Wi-Fi IPv4 address:

```powershell
ipconfig
```

Replace `192.168.1.4` below with that IPv4 address, then run:

```powershell
$env:DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1,192.168.1.4'
$env:PUBLIC_BASE_URL='http://192.168.1.4:8000'
python manage.py runserver 0.0.0.0:8000
```

On the computer, open <http://127.0.0.1:8000/>. On the phone, open
`http://192.168.1.4:8000/`. Do not open `http://0.0.0.0:8000/`; it is only the
server listening address.

If Windows Firewall prompts for access, allow Python on private networks. Create
or download QR codes only after setting `PUBLIC_BASE_URL`, so they contain the
phone-accessible address.

## Quality check

```powershell
python manage.py check
python manage.py test
```
