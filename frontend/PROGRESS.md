# Frontend Progress

_Last updated: 2026-12-19_

Status of the Expo app: what is built, what is still a placeholder, and what comes next. The screens are built from the DiagnosisCloud designs on page 1 of the [Figma file](https://www.figma.com/design/6DFreMInyAv75dL3sLb8G0/Untitled?node-id=0-1).

## Summary

| Area | Status |
|---|---|
| Expo SDK | ✅ SDK 58 |
| Routing (Expo Router) | ✅ All 30 visible Figma screens have a route |
| Design tokens (colors, fonts) | ✅ Taken from Figma variables |
| Shared components | ✅ All components from the Figma components frame |
| Onboarding & profile setup (1.1–1.6) | ✅ Built (1.7 Insurance removed); no login, profile kept in memory only (see [Privacy](#privacy-no-login-nothing-saved)) |
| Home & symptom intake (2.1–2.8) | ✅ Built from the Figma frames; the full intake goes to `/combined/predict` |
| Symptom prediction (ML model + Claude) | ✅ Connected (see [Symptom prediction](#symptom-prediction)) |
| OTC screening | ✅ Connected for self-care results; shown on Pharmacy & OTC (see [OTC screening](#otc-screening)) |
| Results & care (3.x) | ✅ Result, Emergency, Find care, Pharmacy & OTC and Condition detail built |
| Chatbots (4.1, 4.2) | ✅ Diagnosis and Medication chat built (see [Chatbots](#chatbots)) |
| Follow-up (4.x) | ⚠️ Export and Feedback built; the Chat tab and a first version of Profile are built; Tracker is a placeholder. History (4.3) was removed |
| Tested on a device | ❔ Type check passes; full walkthrough in Expo Go not yet confirmed |

## Running the app

```
cd frontend
npm install
npx expo start
```

Scan the QR code with Expo Go. The project is on **SDK 58**, so Expo Go must be the SDK 58 version. If you see errors from an old cache, run `npx expo start -c`.

If Expo says package updates are available, run `npx expo install --fix`. Don't run `npm audit fix --force`: it can install versions that don't work with SDK 58.

### Backend for the symptom check

The symptom check needs the backend running. From the repo root:

```
pip install -r requirements.txt -r backend/requirements.txt
cp .env.example .env                      # then set the keys below
cd backend
uvicorn app.main:app --host 0.0.0.0
```

- **Keys in the root `.env`:** `ANTHROPIC_API_KEY` (required for the check and the chatbots). `GOOGLE_PLACES_API_KEY` adds websites and closure checks to Find care; the key's Google Cloud project needs **Places API (New)** enabled, billing on, and the key's API restrictions must allow it. `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are needed for OTC screening; without them the check still works, but Pharmacy & OTC shows no products.
- **Trained model:** `backend/models/lgbm_model.pkl` is gitignored. If it's missing, the first check trains and saves it (about 5 seconds). `python -m ml_layer.train_model` does the same ahead of time and prints the cross-validation score.
- **`--reload` on Windows:** auto-reload can get stuck halfway ("Reloading..." with no "Started server process" after it) and keep serving the old code. If that happens, stop the server and start it again.
- **After editing `.env`:** restart the backend and Expo; both read it only at startup. The project has one `.env`, at the repo root (see the root README).

### Running on a phone

1. In the root `.env`, set `EXPO_PUBLIC_API_URL=http://<your computer's IP>:8000/api/v1`, not `localhost`. On Windows, `ipconfig` shows the IP under "Wi-Fi".
2. Put the phone and the computer on the same network, then restart Expo with `npx expo start -c` so it picks up the `.env` change.
3. Check that the phone can reach the backend: open `http://<IP>:8000/health` in the phone's browser. It should show `{"status":"ok",...}`.

**Guest and campus Wi-Fi block this.** They usually stop devices from connecting to each other. Expo Go on Android then shows `java.io.IOException: Failed to download remote update`. Fixes:
- **Phone hotspot (recommended):** connect the computer to the phone's hotspot. The computer's IP changes, so update the root `.env` and restart Expo.
- **`npx expo start --tunnel`:** the app loads, but the symptom check still can't reach the backend.

After switching networks, fully close Expo Go and scan the new QR code; the "Recently opened" entry points to the old address.

**"Unable to resolve react-native-web" when bundling:** that's the web version (pressing `w`, or opening `localhost:8081` in a browser). Web support isn't installed, and it doesn't affect the phone.

## Project layout

```
frontend/
├── app/                  Routes (one file per screen, Expo Router)
│   ├── _layout.tsx       Root stack: loads fonts, sets the header, lists every route
│   ├── (onboarding)/     Welcome, privacy & consent
│   ├── setup/            Profile setup steps
│   ├── (tabs)/           Home, Chat, Profile (bottom tab bar)
│   ├── intake/           Symptom intake steps and the analyzing screen
│   ├── results/          Triage result, providers, pharmacy & OTC, emergency, condition detail
│   ├── chat/             Diagnosis and medication chatbots
│   └── components.tsx    Component gallery (development only)
├── assets/               Logo and icons exported from Figma
└── src/
    ├── api/client.ts     Backend API calls and response types
    ├── chat/             Chatbot state (useChat.ts) and label formatting (format.ts)
    ├── components/       Shared building blocks used across features: the Figma components (Button,
    │                     Chip, TriageBadge, …) plus ScreenLayout, Checkbox, ScreenPlaceholder, chat UI
    ├── intake/           Symptom intake (2.x)
    │   ├── content.ts        Options and questions (+ bodyAreaQuestions.ts)
    │   ├── request.ts        Builds the prediction request
    │   ├── state.tsx         Holds intake answers, the prediction result and the OTC result
    │   └── components.tsx    UI pieces shared by the intake screens
    ├── profile/          Profile setup (1.3–1.6)
    │   ├── content.ts        Options
    │   ├── state.tsx         Holds the profile (memory only)
    │   └── components.tsx    UI pieces shared by the setup screens
    ├── results/          Results & care (3.x) and follow-up (4.x)
    │   ├── urgency.ts        What each urgency level shows
    │   ├── pdf.ts            The export PDF
    │   ├── otc.ts            Turns the OTC screening result into what Pharmacy & OTC shows
    │   ├── components.tsx    UI pieces shared by the results screens
    │   └── PlacesList.tsx    Maps search button (used by Find care); its nearby-places list is unused
    └── theme/index.ts    Colors, fonts and the shared card style
```

**Where code goes:** a feature's content, state and UI pieces live together in its folder (`src/intake/`, `src/profile/`, `src/results/`). Only code used by more than one feature goes in `src/components/`. Screens in `app/` stay thin and import from these.

Use the `@/` alias for anything in `src/`, for example `import { colors } from '@/theme'`. Inside a feature folder, import its own files relatively (`./state`). Use colors from `theme` rather than writing hex values, and spread `card` for the bordered white card (`{ ...card, gap: 10 }`).

## Design tokens

[src/theme/index.ts](src/theme/index.ts) holds the values from Figma:

- **`colors`:** the named colors used by components (`brandPrimary`, `textSecondary`, `triageRed`, …). Use these in screens.
- **`palette`:** the full color ramps from the ColorPalette frame (grey, secondary, tertiary, quaternary).
- **`triageTones`:** `green`, `yellow` and `red`, each with `color` and `background`. Used by `Pill`, `TriageBadge` (its `TRIAGE_LEVELS` gives each level's title, icon and tone), the Profile triage card and the PDF; use it instead of the `triage*` colors when something follows the triage level.
- **`fonts`:** Inter in Regular, Medium, SemiBold and Bold. Set `fontFamily` from here rather than using `fontWeight`.

**Page layout:** screens under the stack header use 24px side padding and a 12px top padding (`IntakeLayout`, `ResultsLayout`, and the result and consent screens). Page titles are 24px bold, subtitles 14px secondary, and headings between cards 18px bold: use `resultStyles` from [src/results/components.tsx](src/results/components.tsx) on results screens. Don't repeat the header title as the page title. Welcome, Home, Analyzing, Emergency (red full-screen alert) and Export (sheet) have their own layouts from Figma.

## Components

All in [src/components/](src/components/). To see them together, open the `/components` route (the Component gallery); no screen links to it.

| Figma | Component | Notes |
|---|---|---|
| Header/Back | `HeaderBack` | Header for every stack screen (set in `app/_layout.tsx`) |
| Header/Brand | `HeaderBrand` | Logo and notifications bell |
| Nav/Bottom | `NavBottom` | Bottom tab bar |
| Button | `Button` | `primary` and `hero` styles, optional icon and loading state |
| Stepper | `Stepper` | Intake progress, steps 1–3 |
| Chip | `Chip` | Selectable tag |
| Triage Badge | `TriageBadge` | `self-care`, `appointment`, `emergency` |
| Card/Diagnosis | `DiagnosisCard` | Ranked condition with likelihood level |
| (logo) | `Logo` | Sizes: `header`, `home`, `welcome` |
| (icons) | `Icon` | Figma SVG icons; `color` recolors them |
| — | `ChatView`, `ChatPanel`, `ChatTag` | Chat screen (intro card, avatar bubbles, typing dots, suggestions), the summary panel above the input, and its tags ([chat.tsx](src/components/chat.tsx)) |
| — | `ScreenPlaceholder` | Simple screen for screens not built yet (Tracker): an optional message, content and buttons; no Figma notes are shown |
| — | `SelectField` | Dropdown styled like `TextField`; opens a bottom sheet list scrolled to the current choice (age on 1.3). Uses React Native's Modal, no extra package |
| — | `OptionCard` | Tappable card with an icon, title, description and chevron; used on 2.2, Chat and Profile. Can be disabled, or tinted with `accent` colors |
| — | `TabPage`, `TabSection` | Tab screen body: title, subtitle, then sections with 18px headings |

## Screen status

**Placeholder** means the route exists and the navigation buttons work, but the Figma design hasn't been built yet. Placeholders show only a short message and their buttons; what's left to build is noted in a comment at the top of the screen's file.

| # | Figma frame | Route | Status |
|---|---|---|---|
| 1.1 | Splash / Welcome | `/welcome` | ✅ Built |
| 1.2 | Privacy & Data Consent | `/consent` | ✅ Built (privacy points reworded, see [Privacy](#privacy-no-login-nothing-saved)) |
| 1.3 | Profile · Basic info | `/setup/basic` | ✅ Built. Age is a dropdown (Under 1 to 120, the backend's range) instead of a typed field |
| 1.4 | Profile · Allergies | `/setup/allergies` | ✅ Built (no reaction field) |
| 1.5 | Profile · Medications | `/setup/medications` | ✅ Built. Typed entries are names only; dose and frequency come from the Medication chat. No scan button |
| 1.6 | Profile · Ongoing conditions | `/setup/conditions` | ✅ Built (tracker note left out) |
| 1.7 | Profile · Insurance | — | Removed: the NPI Registry can't tell which plans a provider accepts, so the app can't use it. Conditions (1.6) now finishes setup |
| 2.1 | Home Dashboard | `/home` | ✅ Built |
| 2.2 | Intake · Chief complaint | `/intake` | ✅ Built as a choice between the body map (2.3) and the diagnosis chat (4.2). The Figma frame's free-text box, Speak button and "Common symptoms" chips are left out |
| 2.3 | Intake · Body map | `/intake/body-map` | ✅ Built; several areas at once |
| 2.4 | Intake · Follow-up question | `/intake/follow-up?q=<n>` | ✅ Built |
| 2.5 | Intake · Severity & duration | `/intake/severity` | ✅ Built |
| 2.6 | Intake · High-risk check | `/intake/high-risk` | ✅ Built |
| 2.7 | Intake · Confirmation summary | `/intake/summary` | ✅ Built |
| 2.8 | Loading / Analysis | `/intake/analyzing` | ✅ Built; calls `/combined/predict` |
| 3.1a–c | Triage Result (3 versions) | `/results` | ✅ Built from 3.1a/3.1b, one version per triage level (self-care, see a doctor, emergency): next step, "See a doctor if you notice" (self-care), expandable condition cards with matching symptoms and "Why this match". Likelihood levels instead of match % |
| 3.2 | Emergency Escalation | `/results/emergency` | ✅ Built; Call 911, poison control (not yet matched to Figma) |
| 3.3 | Provider Recommendations | `/results/providers` | ✅ Built: the person enters a ZIP code and the NPI Registry (free, no key) lists clinicians for the recommended specialty. Shows the 6 active listings closest to the ZIP that match the filters, each with its update month (the distance is used only for ordering, not shown); ties in distance go newest first, and deactivated NPIs are dropped. Distance is measured between ZIP code centers, from the US Census 2024 ZCTA Gazetteer file bundled at [backend/app/data/zip_centroids.csv](../backend/app/data/zip_centroids.csv) (public domain); a ZIP missing from it (PO boxes, some businesses) has no distance and goes last. The search only widens to ZIPs sharing the first 3 digits, so rural areas can show few results. Each shown provider is looked up on Google Places (`/providers/listing`): a **Website** link appears when Google has one at the same address, and practices Google marks permanently closed are hidden and replaced by the next one. Needs `GOOGLE_PLACES_API_KEY`; without it (or if Google refuses the key) the list still works, just without websites or closure checks. No ratings, insurance, time slots or online booking; people call to book |
| 3.5 | Pharmacy & OTC | `/results/pharmacy` | ✅ Built from the OTC screening result with the app's components (see [OTC screening](#otc-screening)). Differs from the Figma frame: no map, opening hours or prices; "Search “Pharmacy” in Maps" instead |
| 3.6a–b | Condition Detail | `/results/condition/[name]` | ✅ Built: two tabs filled from MedlinePlus (see [Condition details](#condition-details)). No OTC section |
| 4.1 | Medication Chatbot | `/chat/medication` | ✅ Built (see [Chatbots](#chatbots)) |
| 4.2 | Diagnosis Chatbot | `/chat/diagnosis` | ✅ Built (see [Chatbots](#chatbots)) |
| — | Chat tab | `/chat` (tab) | ✅ Built; an option card for each chatbot |
| 4.5 | Export & Share Sheet | `/export` | ✅ Built; PDF of the triage result, share sheet and print. Opened from the result screen and Profile's **Export session** |
| 4.6 | Post-Diagnosis Feedback | `/feedback` | ✅ Built; checklist, when to seek care, "Was this helpful?" (not yet matched to Figma) |
| 4.7 | Chronic Condition Tracker | `/tracker` | Placeholder (needs saved data); no screen links to it |
| 4.8 | Profile & Settings | `/profile` (tab) | ⚠️ Partly built: option cards for Edit health profile, the latest **Triage level** (in its triage color; opens the result, 3.1) and **Export session** (both disabled until a check is finished), plus a privacy note. The Figma sections still to build are listed in a comment in [profile.tsx](app/(tabs)/profile.tsx) |

**Not included:**
- **1.8 Language** and **3.4 Virtual Visit:** hidden in Figma.
- **4.3 Session History:** removed from the tab bar; the app saves no sessions. Export the current session from Profile instead.
- **4.4 Doctor-Facing PDF:** a generated document, not an app screen. ✅ Built in [src/results/pdf.ts](src/results/pdf.ts) and shared from 4.5. It has no patient name or session ID (neither is collected), and likelihood levels instead of match %. After the possible conditions, it adds a section for the triage level:
  - **Self-care:** the OTC options from the screening (up to 6, as on Pharmacy & OTC), with any interaction, label and shared-ingredient warnings, labelled "not a prescription" and "not reviewed by a pharmacist or doctor".
  - **See a doctor:** the same top 6 providers as Find care (name, credential, specialty, address, phone, listing update date) from the person's last Find care search, kept in the intake state. Without a search, the Export screen offers "Find providers" first.
  - **Emergency:** no extra section.

## Intake flow

Home → **2.2** choose "Pick a body area" (**2.3**) or "Chat with the AI assistant" (**4.2**, which goes straight to analysis) → **2.4** one screen per follow-up question → **2.5** severity, duration, trend → **2.6** high-risk groups → **2.7** review → **2.8** analyzing → results.

**Follow-up questions** are split between two places:
1. **Bottom of the body map (2.3):** several areas can be selected; tapping one again (or its pill) removes it, along with its answers and the symptoms picked for it there. Symptoms also offered by another selected area stay. The general questions are asked once: fever, "Right now, do you have any of these?" (chest pain, shortness of breath, fainting) and "Did this start after an injury?". Then each selected area lists its symptom chips and its questions (up to 8) from [src/intake/bodyAreaQuestions.ts](src/intake/bodyAreaQuestions.ts) (where exactly, what it feels like, how it started, related symptoms and warning signs). Continue stays disabled until they're all answered. This inline layout isn't in the Figma file.
2. **Follow-up screens (2.4), one question each:** questions for the selected symptom chips, skipping any the body-area set already covers (`covers`). If the body map was skipped, the general questions are asked here instead. If there's nothing left to ask, the flow goes straight to severity (2.5).

A question can:
- **have its own options:** without `options`, it uses Yes / No / I don't know;
- **allow several answers:** `multiple`, where an `exclusive` option such as "None of these" clears the others;
- **be conditional:** `when.answer` shows it only after a particular earlier answer, for example "Is there blood in the vomit?" only after answering Yes to "Are you vomiting?". Area questions about an injury (e.g. "Can you put weight on it?") appear only after Yes to the general injury question, so people usually see 4–7 per area.

To add or change questions, edit the data files. The screens don't need changes.

- **Editing from the review:** tapping a row on 2.7 opens that step with `?edit=1`. Its main button then returns to the review instead of moving forward.
- **What the backend receives:** `symptoms` (the chips, else the chat's words, else one entry per body area), `follow_up_answers` (question id → selected options), `age`, `sex`, `duration_days` and the profile (allergies, medications, conditions, blood pressure, smoking). Everything else (description, body areas, the full follow-up questions and answers, severity, trend, high-risk groups) goes in `notes`. See [src/intake/request.ts](src/intake/request.ts).

## Symptom prediction

The analyzing screen calls `POST /combined/predict` ([backend/app/api/routes/combined_prediction.py](../backend/app/api/routes/combined_prediction.py)), which runs the prediction below and then [OTC screening](#otc-screening), and returns `{ prediction, otc }`. `/predict` still exists on its own but the app no longer calls it.

The ML model ranks what it recognizes; Claude weighs that ranking against everything else and makes the final call.

1. **Matching** ([backend/app/prediction/symptom_map.py](../backend/app/prediction/symptom_map.py)): the backend matches `symptoms` and `follow_up_answers` to the model's dataset symptoms (e.g. "Rash" → `skin_rash`, "Sneezing" on the cold-symptoms question → `continuous_sneezing`). Reported symptoms with no match go into an **unmatched** list. Chips with no match today: Ear pain, Eye pain, Hoarse voice, Numbness or tingling, Swelling, Pain when breathing.
2. **Ranking** ([backend/app/prediction/ml_model.py](../backend/app/prediction/ml_model.py)): the LightGBM model from `backend/ml_layer/` returns the top 5 conditions. It only knows 41 diseases.
3. **Claude** ([backend/app/prediction/claude_client.py](../backend/app/prediction/claude_client.py)) receives the reported symptoms, the model's candidates, the symptoms the ranking used, the coverage (e.g. "2 of 3 reported symptoms"), the unmatched symptoms, the profile and `notes`. Its prompt tells it to give the ranking less weight when coverage is low, to include conditions outside the ranking when the answers point there, and to base urgency on everything reported, escalating for red flags.
4. **Response:** Claude's result (`conditions`, `urgency` (one of three levels: `self_care`, `see_doctor`, `emergency`; "see a doctor" covers both "in a day or two" and "today at urgent care", and Claude's `next_step` says which, with `recommended_specialty` set to "Urgent care" when it's today), `recommended_specialty`, `advice`, `disclaimer`) plus `model_candidates` (name, probability, `match_score`), `model_symptoms` and `unmatched_symptoms`. The results screen has a "Model ranking" box for them, hidden by `SHOW_MODEL_RANKING = false` in [app/results/index.tsx](app/results/index.tsx); set it to `true` to show it.

Example: Rash + Fatigue + Ear pain. The model ranks dengue first from rash and fatigue alone; Claude puts a viral rash and an ear infection first, keeps dengue as low likelihood because no fever was reported, and recommends seeing a doctor.

Tests are in [backend/tests/test_predict_ml.py](../backend/tests/test_predict_ml.py) and [test_predict_profile.py](../backend/tests/test_predict_profile.py). One of them checks that every mapped name is a real dataset symptom.

## OTC screening

OTC screening runs only when Claude's urgency is **self-care**. For any other urgency, `otc.status` is `skipped_due_to_urgency` and no products are looked up. If screening fails, the prediction is still returned and `otc.status` is `unavailable`.

**Backend** ([backend/otc_module/](../backend/otc_module/), called through [backend/app/services/otc_bridge.py](../backend/app/services/otc_bridge.py)):
1. The bridge passes the first 5 `symptoms`, the person's `age`, the profile's medication names and its allergies to the `/otc/symptom-safety-workflow` logic ([routers/otc_symptom_safety.py](../backend/otc_module/routers/otc_symptom_safety.py)).
2. **Stops early** if the symptoms contain emergency red flags or a wound that needs assessment, or if the person is under 2 (`skipped_age_assessment`: "ask a doctor or pharmacist") ([symptom_red_flags.py](../backend/otc_module/services/symptom_red_flags.py), [otc_wound_safety.py](../backend/otc_module/services/otc_wound_safety.py)).
3. **Recognizes symptoms** into OTC categories with its own vocabulary ([symptom_engine.py](../backend/otc_module/services/symptom_engine.py), [otc_coverage.py](../backend/otc_module/services/otc_coverage.py)), separate from the ML model's `symptom_map.py`.
4. **Finds products** for each category from openFDA drug labels, filtered for relevance and body site, then checks each against the `otc_products` catalog in Supabase. Products with an ingredient matching a reported allergy, or with too little ingredient information, are dropped; products whose label doesn't fit the person's age are dropped ([otc_age.py](../backend/otc_module/services/otc_age.py): infant products never shown from age 2; children's products, found by brand name or the FDA wording "does not contain directions or complete warnings for adult use", only for ages 2–11; adult products for under-12s only when the label's directions allow their age; no aspirin or other salicylates under 18; unknown age is treated as an adult); candidates with different active ingredients are preferred.
5. **Chooses** up to 10 catalog-verified products to screen ([otc_selection.py](../backend/otc_module/services/otc_selection.py)). Every symptom gets a turn, one product per symptom per round in reported order (before, the first symptom's products filled all 10 slots). Within a symptom, single-ingredient products come first, then products found for more of the person's symptoms; a combination product never moves ahead for covering more. Each candidate gets `covers_symptoms`.
6. **Screens** those products: allergy and label warnings, and drug–drug interactions with the person's medications from the `ddinter_interactions` table (medication names are resolved through RxNav).
7. Every product is marked `not_clinically_cleared`; `approved_recommendations` is always empty.

**Pharmacy & OTC screen** ([app/results/pharmacy.tsx](app/results/pharmacy.tsx), logic in [src/results/otc.ts](src/results/otc.ts)): opened from the self-care result's **See pharmacy options** button.
- **Products:** up to 6 catalog-verified, allergy-screened products, one per symptom per round in the order the symptoms were reported (the backend's screening order, `products_submitted_for_screening`). With one symptom that's its top 6; with three, two rounds of three. Each card shows the brand name, NDC, the person's symptoms it was found for (`covers_symptoms`), a "Several active ingredients" pill for combination products, a red "See warnings below" pill if a warning applies to it, and a link to its label on DailyMed. Products with an ingredient matching a reported allergy are never shown.
- **Order on screen:** "Ask a pharmacist before taking any of these" at the top, then the products, then the Warnings box, the screening summary and the disclaimer at the bottom.
- **Warnings box:** possible drug interactions (DDInter), FDA label warnings for the person's medications, an active ingredient shared by two of the shown products, medications that couldn't be identified, and a failed interaction check. Warnings about products that aren't shown are left out.
- **Always shown:** "Ask a pharmacist before taking any of these", a summary of how many allergies and medications were checked, a disclaimer, and "Search “Pharmacy” in Maps" at the bottom.
- **Other states:** for non-self-care results, or when the backend stops for red flags or a wound, it says to talk to a doctor or pharmacist first. If the screening or the FDA / catalog lookup failed (for example, Supabase keys not set), it says OTC options couldn't be checked.

**Notes on the backend:**
- `otc_module/main.py` is also a standalone FastAPI app with more `/otc` endpoints (search, labels, several other safety checks). Only `/otc/symptom-safety-workflow` and `/combined/predict` are included in the main API.
- [backend/app/services/external/otc_bridge.py](../backend/app/services/external/otc_bridge.py) is an unused copy of `otc_bridge.py`. `otc_module/routers/services/drug_normalizer.py` and `otc_module/routers/import_ddinter_all.py` are unused copies too.
- There are no backend tests for the OTC code yet.

## Chatbots

Both chatbots use the shared chat UI in [src/components/chat.tsx](src/components/chat.tsx) and the [`useChat`](src/chat/useChat.ts) hook. The server keeps no chat state, so every turn sends the whole conversation (up to 40 messages of 2,000 characters each). Each turn, Claude replies and returns a structured list, which the app shows in a panel above the input. If Claude refuses or the API fails, the endpoint returns 502 and the chat shows a Retry button.

**Layout (both chats):** an intro card at the top says what the assistant does and that nothing is saved; assistant replies have an avatar; a typing indicator shows while Claude replies; suggestions are listed under "Try one of these" until the first message; "Start over" appears under the conversation once it has started. Each bot passes its own `intro` to `ChatView`.

- **Diagnosis chat (4.2, `POST /chat/symptoms`):** opened from intake 2.2, the result screen ("Ask the diagnosis assistant") and the Chat tab. The chat icon beside the condition detail (3.6) footer button was removed. Claude maps what the person says onto the ML model's dataset symptoms and asks for a 1–10 severity for each. Symptoms that don't match go in an "Also mentioned" list. Red flags are checked by fixed backend rules ([backend/triage/red_flags.py](../backend/triage/red_flags.py)), not by Claude; if one matches, the panel switches to "Call 911". Once the person confirms the list, **See possible matches** fills the intake state (symptom labels, their words as the complaint, the worst rating as mild / moderate / severe) and opens 2.8.
- **Medication chat (4.1, `POST /chat/medications`):** opened from the Chat tab. Claude builds the list of medications with generic name, dose, unit, frequency, route and whether it's OTC. Entries missing a detail show as "needs how often", etc. Claude is told not to give advice about interactions or dosing. **Save to my profile** updates the in-memory profile: entries for the same drug are replaced and others are kept. The check sends complete entries as structured `medications` and the rest as `medication_names`.

## Condition details

`POST /api/v1/conditions/detail` fills 3.6. The backend looks the condition up on **MedlinePlus** (U.S. National Library of Medicine, free, no key; [backend/app/services/external/medlineplus.py](../backend/app/services/external/medlineplus.py)), then Claude sorts only that text into the Figma sections and marks the symptoms the person reported ("You") and any treatment they're allergic to. Nothing is added beyond the source, and sections it doesn't cover are hidden. The footer links to the MedlinePlus page. MedlinePlus sometimes covers a condition under a broader topic (strep throat → "Streptococcal Infections"); the hero then says so. If there's no MedlinePlus page, the screen shows why the condition came up and a "Search MedlinePlus" button.

The Treatment options frame's OTC section is not on this screen; OTC products appear only on Pharmacy & OTC. Details are kept in memory for the session only.

## Privacy: no login, nothing saved

Because of HIPAA, the team decided not to store user health information in a database. The app goes further: there are no accounts, and nothing is saved on the phone either.

- **What's kept:** the profile ([src/profile/state.tsx](src/profile/state.tsx)) and the intake answers, prediction and OTC result ([src/intake/state.tsx](src/intake/state.tsx)) live in memory only. Intake data is cleared when a new check starts; everything is gone when the app closes.
- **What leaves the phone:** during a check, the answers and profile go to the backend, which ranks them with the ML model and sends them to Claude. For self-care results, the OTC screening also looks up symptom categories on openFDA, medication names on RxNav, and product, ingredient and medication names in the Supabase drug tables. In the chatbots, the whole conversation goes to the backend and on to Claude every turn. The backend doesn't log or save any of it. Keep it that way: the Supabase tables hold drug reference data only, and the unused `SymptomCheck` table and user-data schema shouldn't be wired up.
- **Export:** the PDF is written to the app's cache only while sharing, then deleted. It includes the result, possible conditions, age, sex, symptoms and intake answers. Once shared, it's kept by whatever app the person sends it to.
- **Onboarding every launch:** nothing is remembered, so Welcome, Privacy & consent and profile setup show on every launch.
- **Consent screen wording:** the Figma frame says "Encrypted end-to-end … at rest", "HIPAA compliant" and "Export or delete your history anytime in Settings". None of these is true for this app (nothing is stored, and HIPAA compliance would require a signed agreement, a BAA, with the AI provider). The three points were rewritten to describe what the app actually does. The text is in `POINTS` in [app/(onboarding)/consent.tsx](app/(onboarding)/consent.tsx); the Figma frame should be updated to match.
- **Other wording changed:** the analyzing screen (2.8) mentions "your health profile" and "Checking allergies & medications" only when the profile has allergies, medications or conditions; otherwise the step reads "Checking for warning signs". The 1.6 note about unlocking the Chronic Condition Tracker was left out, since the tracker would need saved data.

## Open questions

- **Match percentage (decided):** likelihood levels (High / Medium / Low) instead of a match % on the result cards, condition detail and PDF, since Claude's conditions often aren't in the ML model and can't be scored.
- **Symptom mappings need review:** which chips and follow-up answers count as which dataset symptom (e.g. "Fever" → `high_fever`, "Bloating" → `distention_of_abdomen`) is in [backend/app/prediction/symptom_map.py](../backend/app/prediction/symptom_map.py). The OTC module has its own symptom vocabulary. Someone with clinical knowledge should check both.
- **Keep the mappings in sync:** `symptom_map.py` uses the question ids and option text from [src/intake/content.ts](src/intake/content.ts) and [src/intake/bodyAreaQuestions.ts](src/intake/bodyAreaQuestions.ts). If an option is renamed there, update the backend too, or that answer silently stops reaching the model.
- **Red flags in the prediction are only in Claude's prompt:** a stronger version would have the backend set a minimum urgency for certain answers (for example, blood in vomit → at least see a doctor). This needs a clinical decision on which answers count. (The chatbot and OTC screening already use fixed rules.)
- **Nearby pharmacies:** Pharmacy & OTC links to a Maps search instead of listing pharmacies. A list in the app would need `GOOGLE_PLACES_API_KEY` (`PlacesList` and `/providers/nearby` already exist). The Figma frame should be updated to match the built screen.
- **Chat tab:** it lets you choose between the diagnosis and medication chatbots. Should one of them be the tab itself?
- **Tab headers:** Chat and Profile use a plain title header for now.
- **Follow-up questions need review:** the general questions, the body-area questions in [src/intake/bodyAreaQuestions.ts](src/intake/bodyAreaQuestions.ts) and the symptom questions in [src/intake/content.ts](src/intake/content.ts) were written as a starting point. Someone with clinical knowledge should review them, especially the warning-sign questions, before real use.
- **Tracker needs saved data:** the Chronic Condition Tracker (4.7) was designed around stored data. Decide whether to drop it, or what it shows when nothing is saved. Profile & Settings (4.8) can show and edit the in-memory profile ("Edit health profile" already reopens setup).
- **Profile setup every launch:** answering four profile screens each time the app opens is a lot. Consider letting people skip setup, or making it optional from the Profile tab.
- **Terms and Privacy Policy:** the welcome and consent screens refer to Terms & Conditions, a Terms of Service and a Privacy Policy, but none of these documents exist yet.

## Next steps

1. **Walk through the app in Expo Go** on a phone (see [Running on a phone](#running-on-a-phone)): Welcome → consent → Home → intake → results → Pharmacy & OTC, against the Figma frames.
2. **Get the symptom mappings, OTC symptom vocabulary and follow-up questions reviewed** (see Open questions).
3. **Add backend tests for OTC screening** and remove the unused duplicate files (see [OTC screening](#otc-screening)).
4. **Update the Figma file** to match what was built: the consent claims and the 1.6 tracker note listed under Privacy, "of 6" on the profile progress bar (the app shows "of 4": 1.7 Insurance was removed and 1.8 Language is hidden), removing the Insurance frame, and the Pharmacy & OTC screen.
5. **Match the remaining screens to Figma** (Emergency 3.2, Feedback 4.6).
6. **Build Profile & Settings (4.8)**; the comment at the top of [profile.tsx](app/(tabs)/profile.tsx) lists what each section needs.
7. **Decide the tracker** (4.7) now that nothing is saved: build it from its Figma frame or drop it.
