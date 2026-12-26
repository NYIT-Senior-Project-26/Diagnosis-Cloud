# Diagnosis Cloud

Diagnosis Cloud is a symptom checker for phones and the web. You describe how you feel, and it suggests:
- what the cause might be;
- how urgently to get care: self-care, see a doctor, or emergency;
- what to do next: over-the-counter (OTC) options to ask a pharmacist about, or nearby providers.

It's an NYIT senior project. It's an educational tool, not a medical diagnosis.

## Live Demo

| | Link |
|---|---|
| 🌐 **Website** | [diagnosis-cloud-web.onrender.com](https://diagnosis-cloud-web.onrender.com/welcome) |
| 📊 **Presentation slides** | [View on Google Slides](https://docs.google.com/presentation/d/1uQeq1reO6bRtJ3mKfFuI35_ADNHMmboe__MFoASPXBQ/edit?usp=sharing) |

> **Note:** The first request may take about a minute while the server wakes up.

> **Disclaimer:** This is a student project for educational use only. It does not provide medical diagnoses. In an emergency, call 911. Please don't enter real personal health information.

## What it does

- **Symptom check:** answer guided questions about where it hurts, how long it's lasted and how bad it is, or describe it in a chat. Every check starts fresh.
- **Possible conditions:** a ranked list with likelihood levels, the matching symptoms and a plain-language "why this match" for each.
- **Three triage levels:**
  - **Self-care:** at-home care plus OTC options.
  - **See a doctor:** includes urgent care when it should be today.
  - **Emergency:** call 911.
- **Emergency rules:** red-flag symptoms, like chest pain with shortness of breath, always trigger the emergency level. A fixed set of rules makes that call, not the AI.
- **OTC options:** for self-care results only. Products are found from FDA drug labels that mention your symptoms. They're checked against the app's OTC catalog and filtered by age and allergies. They're also screened for interactions with the medicines you take, and any interaction becomes a warning. Every product comes with a reminder to ask a pharmacist.
- **Find care:** the closest active doctors to a ZIP code, from the national NPI provider registry. When available, the results add websites and remove permanently closed practices.
- **Condition details:** easy-to-read information from MedlinePlus (U.S. National Library of Medicine).
- **Health profile:** age, sex, allergies, medications and conditions, used to tailor results. The medication chat can add to or remove from your medication list.
- **Doctor summary PDF:** a one-page report of the result, your answers and the possible conditions, plus OTC options or nearby providers. Share or print it from the app or the website.
- **Privacy:** no account and no login. Nothing is saved on the phone or the server, and closing the app clears the session.

## Architecture

```mermaid
flowchart LR
    subgraph Clients
        A["📱 Android app<br/>(Expo / React Native)"]
        W["🌐 Website<br/>(same app, built for the web)"]
    end

    subgraph Backend["FastAPI backend (Docker on Render)"]
        API["API gateway<br/>/api/v1"]
        RF["Red-flag rules<br/>(fixed, rule-based)"]
        ML["ML model<br/>LightGBM: 41 conditions, 132 symptoms"]
        LLM["Claude<br/>final ranking, explanations, chatbots"]
        OTC["OTC module<br/>discovery · age filter · safety screen"]
        CARE["Find care<br/>closest providers to a ZIP"]
    end

    subgraph External["External services"]
        ANT["Anthropic API"]
        FDA["openFDA<br/>drug labels"]
        RX["RxNav<br/>drug name lookup"]
        SB[("Supabase (PostgreSQL)<br/>OTC catalog · DDInter interactions")]
        NPI["NPI Registry"]
        GP["Google Places<br/>websites · closures"]
        MP["MedlinePlus"]
    end

    A -->|HTTPS / JSON| API
    W -->|HTTPS / JSON| API
    API --> RF
    API --> ML
    ML --> LLM
    RF --> LLM
    LLM --> ANT
    API --> OTC
    OTC --> FDA
    OTC --> RX
    OTC --> SB
    API --> CARE
    CARE --> NPI
    CARE --> GP
    API -->|condition details| MP
    MP --> LLM
```

### How a symptom check flows

1. **Intake:** the app collects your symptoms, and your profile if you set one up, and sends one request to `POST /api/v1/combined/predict`.
2. **Red-flag check:** fixed rules look for emergency patterns first.
3. **Ranking:** the LightGBM model ranks the 41 conditions it knows from your symptoms.
4. **Final call:** Claude reviews the ranking along with your answers and profile. It picks the top conditions, explains each one, and sets the triage level and next step. Red-flag rules always override it.
5. **Next step:**
   - **Self-care:** the OTC module finds and screens products.
   - **See a doctor:** Find care searches the NPI Registry for providers near your ZIP code.
6. **Result:** the app shows the result and can turn it into a PDF for your doctor. Nothing is stored.

## Tech stack

| Layer | Technology |
|---|---|
| App (Android + web) | React Native, Expo SDK 58, Expo Router, TypeScript |
| Backend | Python 3.13, FastAPI, Pydantic |
| Machine learning | LightGBM, trained on a public dataset of symptoms and diseases (4,961 records) |
| AI | Claude (Anthropic API) with structured output |
| Database | Supabase (PostgreSQL): OTC product catalog and DDInter drug–drug interactions |
| Drug data | openFDA drug labels, RxNav (NLM) |
| Care data | NPI Registry (CMS), Google Places API |
| Health content | MedlinePlus (NLM) |
| Hosting | Render: Docker web service (backend) and static site (website); Expo EAS Build (Android APK) |
| Design | Figma |

## Repository layout

| Folder | What's in it |
|---|---|
| `frontend/` | The Expo app: screens (`app/`), shared components and logic (`src/`) |
| `backend/app/` | FastAPI app: API routes, prediction engine, chatbots, provider search |
| `backend/ml_layer/` | Dataset, model training and evaluation |
| `backend/otc_module/` | OTC discovery, catalog check, age filter and interaction screening |
| `backend/triage/` | Red-flag emergency rules |
| `backend/tests/` | Backend test suite (pytest) |

## Safety notice

Diagnosis Cloud doesn't diagnose, treat or prescribe. Results come from what you enter and may be wrong or incomplete. OTC suggestions aren't approved for individual use: always check with a pharmacist or doctor. **If you think you're having a medical emergency, call 911.**
