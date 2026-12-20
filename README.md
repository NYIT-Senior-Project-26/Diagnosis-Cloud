# Diagnosis Cloud

| Layer | Tech | Location |
|---|---|---|
| Frontend | React Native (Expo, TypeScript) | `frontend/` |
| API Gateway | FastAPI (Python) | `backend/app/main.py`, `backend/app/api/routes/` |
| Prediction Engine | Python ML (scikit-learn) + Claude API | `backend/app/prediction/` |
| Database | PostgreSQL (Supabase) | `backend/app/db/`, `backend/supabase/schema.sql` |
| External APIs | Google Places, Zocdoc, GoodRx, RxNav, openFDA, Twilio/Agora | `backend/app/services/external/` |

## Settings (.env)

The whole project uses **one `.env` file at the repo root**. From the repo root:

```bash
cp .env.example .env            # then fill in the keys
```

The backend reads all of it. The app reads only `EXPO_PUBLIC_API_URL` (through `frontend/app.config.js`), so secrets in the same file never reach the app. Never give a secret an `EXPO_PUBLIC_` name. Restart the backend and Expo after editing `.env`.

## Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Interactive API docs: http://localhost:8000/docs. Run the tests with `pytest`.

The trained ML model (`backend/models/lgbm_model.pkl`) isn't in git. If it's missing, the first `/predict` request trains and saves it (about 5 seconds), and later requests reuse it. To train ahead of time instead (this also prints the cross-validation score): `python -m ml_layer.train_model`.

### API endpoints (`/api/v1`)

| Method | Path | Uses |
|---|---|---|
| POST | `/predict` | ML model + Claude |
| POST | `/chat/symptoms` | Claude: chat → ML-ready `Symptom` list (+ red-flag check) |
| POST | `/chat/medications` | Claude: chat → `Medication` list for `Demographic.medications` |
| GET | `/providers/nearby` | Google Places |
| GET | `/providers/availability` | Zocdoc (needs partner access) |
| GET | `/medications/search` | RxNav |
| GET | `/medications/label` | openFDA |
| GET | `/medications/prices` | GoodRx (needs partner access) |
| POST | `/telehealth/token` | Twilio Video |

### Supabase

1. Create a project at https://supabase.com.
2. Run `backend/supabase/schema.sql` in the SQL Editor.
3. Copy the database connection string into `DATABASE_URL` (change `postgresql://` to `postgresql+asyncpg://`), plus `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`.

## Frontend

Requires [Node.js LTS](https://nodejs.org).

```bash
cd frontend
npm install
npx expo install --fix          # aligns package versions with the Expo SDK
npx expo start                  # scan the QR code with Expo Go
```

On a physical phone, set `EXPO_PUBLIC_API_URL` in the root `.env` to your computer's LAN IP (e.g. `http://192.168.1.20:8000/api/v1`) and start the backend with `uvicorn app.main:app --reload --host 0.0.0.0`.

## API keys checklist

| Service | Where to get it | Notes |
|---|---|---|
| Anthropic (Claude) | https://console.anthropic.com | Required for `/predict` |
| Google Places | Google Cloud Console → enable "Places API (New)" | |
| Zocdoc | Zocdoc partner program | Partner-only API |
| GoodRx | GoodRx developer/partner program | Partner-only API |
| RxNav | — | Free, no key |
| openFDA | https://open.fda.gov/apis/authentication/ | Optional key (raises the rate limit) |
| Twilio Video | https://console.twilio.com → API Keys | Account SID + API key SID/secret |
| Agora (alternative) | https://console.agora.io | App ID + certificate |

All secrets live in `backend/.env` or a `.env` at the repo root (both are read; `backend/.env` wins if a key is in both). Never put them in `frontend/.env`: anything prefixed `EXPO_PUBLIC_` is bundled into the app.
