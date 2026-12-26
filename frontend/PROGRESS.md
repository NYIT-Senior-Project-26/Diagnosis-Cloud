# Diagnosis Cloud: Progress

_Last updated: 2026-12-26_

What is built and working in the Expo app (`frontend/`) and the FastAPI backend (`backend/`), and what changed recently. Screens are built from the DiagnosisCloud designs on page 1 of the [Figma file](https://www.figma.com/design/6DFreMInyAv75dL3sLb8G0/Untitled?node-id=0-1).

## Summary

| Area | Status |
|---|---|
| Frontend | ✅ Expo SDK 58, Expo Router; onboarding, profile setup, intake, results, care, chatbots, export and the Chat and Profile tabs built |
| Symptom prediction | ✅ LightGBM ranking + Claude final call, with fixed red-flag rules (`POST /combined/predict`) |
| Triage | ✅ Three levels: self-care, see a doctor, emergency |
| OTC screening | ✅ Self-care results only: up to 6 products, one per symptom per round, age- and allergy-filtered, interaction-checked |
| Find care | ✅ NPI Registry: the 6 active providers closest to a ZIP, with websites and closures from Google Places |
| Condition details | ✅ MedlinePlus content sorted by Claude |
| Chatbots | ✅ Diagnosis chat, and a Medication chat that edits the profile's list |
| Doctor PDF | ✅ Result, conditions, answers, plus OTC options or nearby providers |
| Privacy | ✅ No login; nothing saved on the phone or the server |
| Backend tests | ✅ 249 passing, 2 expected failures (`pytest` in `backend/`) |
| Frontend type check | ✅ `npx tsc --noEmit` passes |

## Recent updates

**Deployment and cleanup (2026-12-26)**
- **Live:** backend on Render (Docker), website as a Render static site, Android APK through EAS Build. See [Deployment](#deployment).
- **Web export:** Share PDF and Print work in the browser.
- **Medication chat:** starts from the profile's list and can add or remove medications; its panel uses the onboarding list style with New and Removed badges.
- **Removed:** the Home bell and the results screen's "Ask the diagnosis assistant" link.
- **Docs:** the root README is now a project overview with an architecture diagram; the old BUILD_STATUS.md snapshot was deleted.

**#21: OTC coverage and age (2026-12-19)**
- **Every symptom gets products:** candidates are picked round by round, one per symptom, in the order the symptoms were reported, with single-ingredient products first ([otc_selection.py](../backend/otc_module/services/otc_selection.py)). Before, the first symptom filled every slot.
- **6 products** on Pharmacy & OTC and in the PDF, each showing every symptom it was found for.
- **Age filter** from the profile's age and the FDA label ([otc_age.py](../backend/otc_module/services/otc_age.py)): no products under 2, children's products only for ages 2–11, no aspirin or other salicylates under 18.
- **Pharmacy layout:** "Ask a pharmacist" at the top, products, then warnings at the bottom.
- **Condition details:** the chat icon beside the footer button was removed.
- **Refactor:** shared triage colors (`triageTones`) and month names; the OTC workflow's repeated responses folded into helpers.
- **Tests:** [test_otc_selection.py](../backend/tests/test_otc_selection.py) and [test_otc_age.py](../backend/tests/test_otc_age.py).

**#20: UI, triage and providers (2026-12-19)**
- **Consistent layout** across screens; Chat and Profile tabs rebuilt with option cards.
- **Profile:** latest triage level (opens the result) and Export session. History tab, tracker link and component gallery link removed.
- **Removed:** the insurance step (1.7), the scan buttons, and 2.2's free-text box. Age is a dropdown.
- **Triage:** three levels; urgent care is part of "see a doctor", with Claude's next step saying how soon.
- **Find care:** the 6 closest active providers, Google Places websites and closures.
- **Doctor PDF:** adds OTC options (self-care) or nearby providers (see a doctor).
- **Pharmacy & OTC** rebuilt; chat UI refreshed; the model-ranking box hidden.

## Running the app

### Backend

From the repo root:

```
pip install -r requirements.txt -r backend/requirements.txt
cp .env.example .env                      # then set the keys below
cd backend
uvicorn app.main:app --host 0.0.0.0
```

- **Keys in the root `.env`:**
  - `ANTHROPIC_API_KEY`: required for the symptom check, the chatbots and condition details.
  - `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`: needed for OTC screening. Without them the check still works, but Pharmacy & OTC shows no products.
  - `GOOGLE_PLACES_API_KEY`: adds websites and closure checks to Find care. The key's Google Cloud project needs **Places API (New)** enabled, billing on, and the key's API restrictions must allow it.
- **Trained model:** `backend/models/lgbm_model.pkl` is gitignored. If it's missing, the first check trains and saves it (about 5 seconds); `python -m ml_layer.train_model` does it ahead of time.
- **After editing `.env`:** restart the backend and Expo; both read it only at startup. There's one `.env`, at the repo root.
- **`--reload` on Windows** can get stuck on "Reloading..." and keep serving old code; stop the server and start it again.

### Deployment

- **Backend:** Render web service from [backend/Dockerfile](../backend/Dockerfile) (root directory `backend`), live at https://diagnosis-cloud.onrender.com (`/health`). Keys are set in Render's Environment, with `APP_ENV=production`. The free plan sleeps after ~15 minutes idle, so the first request can take 30–60 seconds.
- **Web app:** Render static site (root directory `frontend`, build `npm ci && npx expo export --platform web`, publish `dist`, rewrite `/*` → `/index.html`). `EXPO_PUBLIC_API_URL` is set in the site's Environment and built into the app; the site's URL must be in the backend's `CORS_ORIGINS`. On the web, Export builds the PDF in the browser (`html2canvas` + `jspdf`, loaded only on that screen; see [src/results/webPdf.web.ts](src/results/webPdf.web.ts)). **Share PDF** opens the browser's share sheet where it can share files (phones; Chrome, Edge and Safari on desktop) and is labeled **Download PDF** elsewhere. **Print** opens the print dialog in a new tab.
- **Android APK:** EAS Build with [eas.json](eas.json). From `frontend/`: `npx eas-cli login`, then `npx eas-cli build -p android --profile preview`. It builds an installable `.apk` on Expo's servers (package `com.nyit.diagnosiscloud`), with `EXPO_PUBLIC_API_URL` set in the profile, because the build servers can't read the root `.env`. The `production` profile builds an `.aab` for Google Play.

### Frontend

```
cd frontend
npm install
npx expo start
```

Scan the QR code with Expo Go (SDK 58). If you see errors from an old cache, run `npx expo start -c`. For package updates run `npx expo install --fix`, never `npm audit fix --force` (it can install versions that don't work with SDK 58).

**On a phone:**
1. In the root `.env`, set `EXPO_PUBLIC_API_URL=http://<your computer's IP>:8000/api/v1`, not `localhost` (`ipconfig` shows the IP under "Wi-Fi").
2. Put the phone and computer on the same network and restart Expo with `npx expo start -c`.
3. Check the phone reaches the backend: `http://<IP>:8000/health` in its browser should show `{"status":"ok",...}`.

Guest and campus Wi-Fi usually block this (`Failed to download remote update` in Expo Go). Connect the computer to the phone's hotspot instead, update the IP in `.env` and restart Expo. After switching networks, close Expo Go fully and scan the new QR code. **In a browser:** press `w` in Expo (or open `localhost:8081`) to run the web version for quick checks. It logs a harmless "`useNativeDriver` is not supported" warning because the animations fall back to JavaScript on the web.

# Frontend

## Project layout

```
frontend/
├── app/                  Routes (one file per screen, Expo Router)
│   ├── _layout.tsx       Root stack: loads fonts, sets the header, lists every route
│   ├── (onboarding)/     Welcome, privacy & consent
│   ├── setup/            Profile setup (basic info, allergies, medications, conditions)
│   ├── (tabs)/           Home, Chat, Profile (bottom tab bar)
│   ├── intake/           Symptom intake steps and the analyzing screen
│   ├── results/          Triage result, emergency, providers, pharmacy & OTC, condition detail
│   ├── chat/             Diagnosis and medication chatbots
│   ├── export.tsx        Export & share sheet
│   ├── feedback.tsx      Post-check feedback
│   └── components.tsx    Component gallery (open the /components route)
├── assets/               Logo and icons exported from Figma
└── src/
    ├── api/client.ts     Backend API calls and response types
    ├── chat/             Chatbot state (useChat.ts) and label formatting (format.ts)
    ├── components/       Shared building blocks (Figma components, layouts, chat UI, OptionCard, SelectField, TabPage)
    ├── intake/           Intake content, request builder, state and UI pieces
    ├── profile/          Profile setup content, state and UI pieces
    ├── results/          urgency.ts, otc.ts, pdf.ts, providerListings.ts, dates.ts, shared result components
    └── theme/index.ts    Colors, triage tones, fonts and the card style
```

A feature's content, state and UI pieces live in its folder; only code used by more than one feature goes in `src/components/`. Use the `@/` alias for `src/`, colors from `theme` rather than hex values, and spread `card` for the bordered white card.

## Design system

- **Tokens** ([src/theme/index.ts](src/theme/index.ts)): `colors` (named colors from Figma), `palette` (full color ramps), `triageTones` (`green`, `yellow`, `red`, each with `color` and `background`, for anything that follows the triage level) and `fonts` (Inter Regular, Medium, SemiBold, Bold).
- **Page layout:** screens under the stack header use 24px side padding and 12px top padding. Titles are 24px bold, subtitles 14px secondary, headings between cards 18px bold (`resultStyles` on results screens). The header title isn't repeated as the page title. Welcome, Home, Analyzing, Emergency and Export have their own Figma layouts.

**Components** ([src/components/](src/components/)):

| Component | Notes |
|---|---|
| `HeaderBack`, `NavBottom` | Stack header, bottom tab bar |
| `Button` | `primary`, `neutral` and `hero` styles, optional icon and loading state |
| `Stepper`, `Chip`, `Logo`, `Icon` | Intake progress, selectable tag, logo sizes, Figma SVG icons |
| `TriageBadge` | The three triage banners; `TRIAGE_LEVELS` gives each level's title, icon and tone |
| `DiagnosisCard` | Ranked condition with likelihood level |
| `TextField`, `SearchField`, `SelectField` | Inputs; `SelectField` is a dropdown that opens a bottom-sheet list (age on 1.3) |
| `OptionCard` | Tappable card with icon, title, description and chevron; can be disabled or tinted with `accent` |
| `TabPage`, `TabSection` | Tab screen body with title, subtitle and sections |
| `ChatView`, `ChatPanel`, `ChatTag` | Chat screen, the summary panel above the input and its tags |
| `ScreenLayout`, `ScreenPlaceholder` | Scrolling screen with an optional footer; simple message screen |

## Screens

| # | Screen | Route | What it does |
|---|---|---|---|
| 1.1 | Welcome | `/welcome` | Splash and start |
| 1.2 | Privacy & consent | `/consent` | Three privacy points describing what the app actually does (nothing stored) |
| 1.3 | Basic info | `/setup/basic` | Age dropdown (Under 1–120), sex, blood pressure, smoking |
| 1.4 | Allergies | `/setup/allergies` | Search and add allergies by category |
| 1.5 | Medications | `/setup/medications` | Add medication names; dose and frequency come from the Medication chat |
| 1.6 | Ongoing conditions | `/setup/conditions` | Condition chips; finishes setup (step 4 of 4) |
| 2.1 | Home | `/home` | "Check my symptoms" |
| 2.2 | Chief complaint | `/intake` | Choose the body map (2.3) or the diagnosis chat (4.2) |
| 2.3 | Body map | `/intake/body-map` | Several areas; general questions, then each area's symptom chips and questions |
| 2.4 | Follow-up question | `/intake/follow-up?q=<n>` | One question per screen for the chosen symptoms |
| 2.5 | Severity & duration | `/intake/severity` | Severity, duration, trend |
| 2.6 | High-risk check | `/intake/high-risk` | High-risk groups |
| 2.7 | Summary | `/intake/summary` | Review; tapping a row edits that step and returns |
| 2.8 | Analyzing | `/intake/analyzing` | Calls `/combined/predict` |
| 3.1 | Triage result | `/results` | Triage banner, next step and advice, "See a doctor if you notice" (self-care), expandable condition cards with likelihood, matching symptoms and "Why this match", next-step button |
| 3.2 | Emergency | `/results/emergency` | Call 911 and poison control |
| 3.3 | Find care | `/results/providers` | ZIP search; see [Find care](#find-care) |
| 3.5 | Pharmacy & OTC | `/results/pharmacy` | See [Pharmacy & OTC](#pharmacy--otc) |
| 3.6 | Condition detail | `/results/condition/[name]` | Condition details and Treatment options tabs from MedlinePlus; next-step button in the footer |
| 4.1 | Medication chat | `/chat/medication` | See [Chatbots](#chatbots) |
| 4.2 | Diagnosis chat | `/chat/diagnosis` | See [Chatbots](#chatbots) |
| — | Chat tab | `/chat` | Option cards for the two chatbots |
| 4.5 | Export & share | `/export` | PDF preview, Share PDF and Print |
| 4.6 | Feedback | `/feedback` | Checklist, when to seek care, "Was this helpful?" |
| 4.8 | Profile tab | `/profile` | Edit health profile; latest triage level in its color (opens 3.1); Export session (both disabled until a check is done); privacy note |

## Intake flow

Home → **2.2** body map (**2.3**) or diagnosis chat (**4.2**, which goes straight to analysis) → **2.4** follow-up questions → **2.5** severity → **2.6** high-risk → **2.7** review → **2.8** analyzing → **3.1** result.

- **Body map (2.3):** the general questions (fever, "Right now, do you have any of these?", "Did this start after an injury?") are asked once, then each selected area shows its symptom chips and up to 8 questions from [bodyAreaQuestions.ts](src/intake/bodyAreaQuestions.ts). Continue stays disabled until all are answered.
- **Follow-up screens (2.4):** questions for the chosen symptom chips, skipping any the body-area questions already cover.
- **Questions** can have their own options (default Yes / No / I don't know), allow several answers with an exclusive "None of these", or appear only after a particular earlier answer. They're data in [content.ts](src/intake/content.ts) and [bodyAreaQuestions.ts](src/intake/bodyAreaQuestions.ts); the screens don't change.
- **Sent to the backend** ([request.ts](src/intake/request.ts)): `symptoms`, `follow_up_answers`, `age`, `sex`, `duration_days` and the profile (allergies, medications, conditions, blood pressure, smoking); everything else goes in `notes`.

## Results and care

- **Triage result (3.1):** the banner follows the three levels. The next-step button goes to Pharmacy & OTC (self-care), Find care (see a doctor) or Emergency. The model-ranking box is hidden with `SHOW_MODEL_RANKING = false` in [app/results/index.tsx](app/results/index.tsx).

### Find care

- Enter a ZIP; the backend searches the NPI Registry for the recommended specialty ("Urgent care" when Claude says to go today).
- Shows the **6 active providers closest to the ZIP**, ties broken by the most recent listing update. Each card has name and credential, specialty, address, "Listing updated Aug 2026", **Call to book**, Directions and, when Google has one, **Website**.
- Filters by provider type; providers Google lists as **permanently closed** are hidden and replaced by the next one ([providerListings.ts](src/results/providerListings.ts) looks up only the providers on screen, once per session).
- The last search is kept for the PDF.

### Pharmacy & OTC

Opened from the self-care result. Logic in [otc.ts](src/results/otc.ts):
- **Order:** "Ask a pharmacist before taking any of these", then up to **6 products**, then Warnings, the screening summary and the disclaimer, with "Search “Pharmacy” in Maps" in the footer.
- **Product cards:** brand name, NDC, "For headache, fever" pills, a "Several active ingredients" pill, a red "See warnings below" pill when a warning applies, and a DailyMed link.
- **Warnings:** drug interactions (DDInter), FDA label warnings for the person's medications, ingredients shared between shown products, unidentified medications and a failed interaction check, only for products shown.
- **Screening summary:** the age the products are labeled for, and how many allergies and medications were checked.
- **Other states:** "Talk to a doctor or pharmacist first" for non-self-care results, red flags, wounds or under-2s; "We couldn't check OTC options" when the lookup fails.

### Doctor PDF (4.4) and export (4.5)

[src/results/pdf.ts](src/results/pdf.ts): result, possible conditions with likelihood, age, sex, symptoms and intake answers, plus:
- **Self-care:** the same 6 OTC products and warnings, labelled "not a prescription".
- **See a doctor:** the top 6 providers from the last Find care search (the Export screen offers "Find providers" if there wasn't one).

Shared or printed from 4.5, opened from the result screen and Profile. Works in the app and on the website.

## Chatbots

Both use [chat.tsx](src/components/chat.tsx) and [useChat](src/chat/useChat.ts): an intro card, assistant avatar, typing indicator, "Try one of these" suggestions, "Start over", and a structured panel above the input. Every turn sends the whole conversation (up to 40 messages of 2,000 characters); errors show Retry.

- **Diagnosis chat (4.2):** maps what the person says onto the model's symptoms with a 1–10 severity each; fixed backend rules switch the panel to "Call 911" on red flags. **See possible matches** fills the intake and runs the analysis.
- **Medication chat (4.1):** starts from the profile's medications and adds, removes or changes entries (generic name, dose, unit, frequency, route, OTC). The panel lists them like the Medications setup screen, marking New and Removed ones; **Save changes** replaces the in-memory profile list.

## Privacy: no login, nothing saved

- The profile, intake answers, prediction and OTC result live **in memory only**; closing the app clears them, so onboarding and setup show on every launch.
- During a check, answers and profile go to the backend and Claude; OTC screening looks up openFDA, RxNav and the Supabase drug tables. The backend logs and saves none of it.
- The PDF is written to the app's cache only while sharing, then deleted.

# Backend

## Endpoints (`/api/v1`)

| Endpoint | What it does |
|---|---|
| `POST /combined/predict` | The app's symptom check: prediction, then OTC screening for self-care results. Returns `{ prediction, otc }` |
| `POST /predict` | Prediction only |
| `POST /triage` | Emergency screen from fixed red-flag rules (non-emergency levels come from `/predict`) |
| `POST /chat/symptoms` | Diagnosis chat turn |
| `POST /chat/medications` | Medication chat turn |
| `POST /conditions/detail` | Condition details from MedlinePlus, sorted by Claude |
| `GET /providers/search` | NPI Registry providers for a specialty near a ZIP, closest first |
| `GET /providers/listing` | Website and permanent-closure status from Google Places for one provider |
| `GET /providers/nearby` | Google Places providers near coordinates (not used by the app) |
| `GET /medications/search`, `GET /medications/label` | RxNav drug search, openFDA label |
| `POST /otc/symptom-safety-workflow` | OTC screening on its own |
| `POST /telehealth/token` | Twilio Video token (needs Twilio keys; not used by the app) |
| `GET /health` | Health check |

## Symptom prediction

[engine.py](../backend/app/prediction/engine.py):
1. **Matching** ([symptom_map.py](../backend/app/prediction/symptom_map.py)): `symptoms` and `follow_up_answers` are matched to the model's dataset symptoms; the rest go in an unmatched list.
2. **Ranking** ([ml_model.py](../backend/app/prediction/ml_model.py)): the LightGBM model in `ml_layer/` (41 diseases, 132 symptoms) returns the top 5. It trains itself on first use if the model file is missing.
3. **Red flags** ([triage/red_flags.py](../backend/triage/red_flags.py)): fixed rules on what was reported.
4. **Claude** ([claude_client.py](../backend/app/prediction/claude_client.py), `claude-opus-5-5`): weighs the ranking (less when coverage is low) against everything reported and returns up to 5 conditions, `urgency`, `next_step`, `recommended_specialty`, `advice` and, for self-care, `warning_signs`.
5. **Urgency** is `self_care`, `see_doctor` or `emergency`. "See a doctor" covers both "in a day or two" and "today at urgent care"; `next_step` says which, and `recommended_specialty` is "Urgent care" when it's today. Red-flag rules force an emergency, and an emergency is still returned if Claude fails.

The response also carries `model_candidates`, `model_symptoms` and `unmatched_symptoms` for debugging.

## OTC screening

Runs only for self-care results ([combined_prediction.py](../backend/app/api/routes/combined_prediction.py)); a failure returns the prediction with `otc.status: unavailable`. [otc_bridge.py](../backend/app/services/otc_bridge.py) passes the first 5 symptoms, age, medication names and allergies to [otc_symptom_safety.py](../backend/otc_module/routers/otc_symptom_safety.py):

1. **Stops early** for emergency red flags, a wound that needs assessment, or age under 2.
2. **Recognizes** symptoms into OTC categories ([symptom_engine.py](../backend/otc_module/services/symptom_engine.py)) and finds products for each from **openFDA** labels, filtered for relevance and body site.
3. **Checks** each against the Supabase `otc_products` catalog (56,490 rows); drops products matching a reported allergy, with incomplete ingredients, or whose label doesn't fit the person's age ([otc_age.py](../backend/otc_module/services/otc_age.py)).
4. **Chooses** up to 10 for screening ([otc_selection.py](../backend/otc_module/services/otc_selection.py)): one per symptom per round in reported order, single-ingredient first, then products covering more of the person's symptoms. Each candidate gets `covers_symptoms`.
5. **Screens** them for allergy and label warnings and for drug interactions in `ddinter_interactions` (160,235 rows; medication names resolved through RxNav).
6. Every product is marked `not_clinically_cleared`; `approved_recommendations` is always empty.

The OTC module uses the symptoms, never the predicted conditions.

## Find care

- **NPI Registry** ([npi_registry.py](../backend/app/services/external/npi_registry.py), free, no key): maps the specialty text to registry taxonomies, searches the ZIP and widens to nearby ZIPs (same first 4, then 3 digits) when there are few. Keeps only active NPIs.
- **Distance** ([zip_distance.py](../backend/app/services/external/zip_distance.py)): miles between ZIP centers from the US Census 2024 ZCTA file bundled at [zip_centroids.csv](../backend/app/data/zip_centroids.csv). Sorted closest first, then newest listing.
- **Google Places** ([google_places.py](../backend/app/services/external/google_places.py)): Text Search (New) for name and address; the website and closure only count when Google's address has the same ZIP and street number. Results are cached.

## Chat and condition details

- **Chatbots** ([app/chat/](../backend/app/chat/)): stateless; Claude returns a reply plus a structured symptom or medication list. Red flags are checked by the fixed rules, not Claude. A refusal or API failure returns 502.
- **Condition details** ([condition_detail.py](../backend/app/prediction/condition_detail.py), [medlineplus.py](../backend/app/services/external/medlineplus.py)): Claude sorts only the MedlinePlus text into the screen's sections, marks reported symptoms and treatments the person is allergic to, and adds nothing beyond the source.

## Tests

`pytest` in `backend/`: 249 passed, 2 expected failures. They cover prediction and symptom mapping, profile handling, red flags and triage, the chatbots, condition details, providers (search, sorting, distance, Google listings), model auto-training, OTC selection and the OTC age filter.
