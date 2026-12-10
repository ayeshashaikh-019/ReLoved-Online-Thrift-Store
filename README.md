# ReLoved — Online Thrift Store

A Flask and SQLite marketplace prototype for buying and selling pre-loved fashion and accessories.

## Features
- Account registration, sign in, and sign out
- Browse, search, and filter available listings
- Product details and saved items
- Shopping bag and simulated cash-on-delivery checkout
- Order history
- Seller listing form and seller dashboard
- SQLite database with starter listings
- Responsive earthy visual design

## Demo account
- Email: `studio@reloved.local`
- Password: `demo123`

Create your own account to test buyer and seller features. The demo account owns the starter listings.

## Run locally
```bash
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
py app.py
```
Open `http://127.0.0.1:5000`.

The SQLite database is created automatically in the `instance` folder on first run.
