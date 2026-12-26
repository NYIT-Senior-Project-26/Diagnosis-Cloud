import pytest
import app.chat.medication_bot as medication_bot
import app.chat.symptom_bot as symptom_bot
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.chat.llm import ChatUnavailableError, to_api_messages
from app.chat.schemas import ChatMessage
from app.main import app

client = TestClient(app)


def convo(*texts: str) -> dict:
    """Alternating user/assistant messages, starting and ending with the user."""
    roles = ["user", "assistant"]
    return {"messages": [{"role": roles[i % 2], "content": t} for i, t in enumerate(texts)]}


@pytest.fixture
def fake_claude(monkeypatch):
    """Set `fake_claude.turn` to the dict Claude should 'return' this turn."""

    class Fake:
        turn: dict = {}
        calls: list = []
        systems: list = []

    async def fake_structured_turn(system, messages, output):
        Fake.calls.append(messages)
        Fake.systems.append(system)
        return output.model_validate(Fake.turn)

    monkeypatch.setattr(symptom_bot, "structured_turn", fake_structured_turn)
    monkeypatch.setattr(medication_bot, "structured_turn", fake_structured_turn)
    Fake.calls = []
    Fake.systems = []
    return Fake


# ---------------------------------------------------------------------------
# Symptom chat
# ---------------------------------------------------------------------------

SYMPTOMS = "/api/v1/chat/symptoms"


def symptom_turn(symptoms, done=False, unmatched=()):
    return {
        "reply": "Got it.",
        "symptoms": [{"name": n, "severity": s} for n, s in symptoms],
        "unmatched": list(unmatched),
        "done": done,
    }


def test_vocabulary_is_the_model_feature_set():
    vocab = symptom_bot.symptom_vocabulary()
    assert len(vocab) == 131
    assert "skin_rash" in vocab and "spotting_urination" in vocab
    assert all(name in symptom_bot.system_prompt() for name in vocab)


def test_turn_schema_rejects_names_outside_the_vocabulary():
    # This enum is what keeps Claude's output loadable by the ML model
    with pytest.raises(ValidationError):
        symptom_bot._turn_model().model_validate(symptom_turn([("arm_pain", 4)]))


def test_symptoms_become_ml_ready_once_confirmed(fake_claude):
    fake_claude.turn = symptom_turn([("itching", 7), ("skin_rash", 3)], done=True)
    r = client.post(SYMPTOMS, json=convo("I'm itchy (7) with a rash (3). That's all."))
    assert r.status_code == 200
    data = r.json()
    assert data["symptoms"] == [{"name": "itching", "severity": 7}, {"name": "skin_rash", "severity": 3}]
    assert data["ready_for_prediction"] is True
    assert data["emergency"] is False


def test_unrated_symptoms_block_readiness(fake_claude):
    fake_claude.turn = symptom_turn([("cough", 4), ("high_fever", None)], done=True)
    data = client.post(SYMPTOMS, json=convo("cough and a fever")).json()
    assert data["symptoms"] == [{"name": "cough", "severity": 4}]
    assert data["pending_severity"] == ["high_fever"]
    assert data["ready_for_prediction"] is False


def test_not_ready_until_user_confirms(fake_claude):
    fake_claude.turn = symptom_turn([("cough", 4)], done=False)
    assert client.post(SYMPTOMS, json=convo("cough, 4")).json()["ready_for_prediction"] is False


def test_out_of_range_severity_is_treated_as_unrated(fake_claude):
    fake_claude.turn = symptom_turn([("headache", 15)], done=True)
    data = client.post(SYMPTOMS, json=convo("headache, like a 15")).json()
    assert data["symptoms"] == [] and data["pending_severity"] == ["headache"]


def test_duplicates_collapse_and_rated_mention_wins(fake_claude):
    fake_claude.turn = symptom_turn([("cough", 3), ("cough", None), ("cough", 6)], done=True)
    data = client.post(SYMPTOMS, json=convo("cough")).json()
    assert data["symptoms"] == [{"name": "cough", "severity": 6}]


def test_unmatched_complaints_are_reported(fake_claude):
    fake_claude.turn = symptom_turn([("chills", 5)], unmatched=["ringing in my ears", " ", "ringing in my ears"])
    data = client.post(SYMPTOMS, json=convo("chills and ringing in my ears")).json()
    assert data["unmatched"] == ["ringing in my ears"]


def test_red_flags_force_emergency_reply_regardless_of_llm(fake_claude):
    # Severity still unrated: red flags must fire on names alone
    fake_claude.turn = symptom_turn([("chest_pain", None), ("sweating", None)])
    fake_claude.turn["reply"] = "How bad is the chest pain from 1 to 10?"
    data = client.post(SYMPTOMS, json=convo("chest pain and I'm sweating")).json()
    assert data["emergency"] is True
    assert data["red_flags"][0]["rule_id"] == "heart_attack"
    assert data["reply"].startswith("Call 911")
    assert data["ready_for_prediction"] is False  # symptoms aren't a valid payload yet


def test_leading_assistant_greeting_is_dropped_for_the_api():
    msgs = [ChatMessage(role="assistant", content="Hi! What's going on?"), ChatMessage(role="user", content="cough")]
    assert to_api_messages(msgs) == [{"role": "user", "content": "cough"}]


def test_claude_failure_is_502(monkeypatch):
    async def broken(*args):
        raise ChatUnavailableError("The assistant declined to respond to this conversation")

    monkeypatch.setattr(symptom_bot, "structured_turn", broken)
    r = client.post(SYMPTOMS, json=convo("cough"))
    assert r.status_code == 502


# ---------------------------------------------------------------------------
# Medication chat
# ---------------------------------------------------------------------------

MEDS = "/api/v1/chat/medications"


def med(name, frequency="once daily", dosage=None, unit=None, route="oral", prescribed=True, brand_name=None):
    return dict(name=name, brand_name=brand_name, dosage=dosage, unit=unit,
                frequency=frequency, route=route, prescribed=prescribed)


def med_turn(*meds, done=False):
    return {"reply": "Thanks.", "medications": list(meds), "done": done}


def test_medications_become_shared_models(fake_claude):
    fake_claude.turn = med_turn(
        med("Lisinopril", dosage=10, unit="mg"),
        med("Ibuprofen", frequency="as needed", brand_name="Advil", prescribed=False),
        done=True,
    )
    data = client.post(MEDS, json=convo("Lisinopril 10mg every morning, Advil sometimes. That's it.")).json()
    assert data["medications"] == [
        {"name": "Lisinopril", "frequency": "once daily", "dosage": 10.0, "unit": "mg",
         "route": "oral", "prescribed": True},
        {"name": "Ibuprofen", "frequency": "as needed", "dosage": None, "unit": None,
         "route": "oral", "prescribed": False},
    ]
    assert data["incomplete"] == []
    assert data["ready_for_prediction"] is True


def test_missing_frequency_is_incomplete_not_guessed(fake_claude):
    fake_claude.turn = med_turn(med("Metformin", frequency=None, dosage=500, unit="mg"))
    data = client.post(MEDS, json=convo("I take metformin 500")).json()
    assert data["medications"] == []
    assert data["incomplete"] == [{"name": "Metformin", "missing": ["frequency"]}]


def test_dosage_without_unit_is_incomplete(fake_claude):
    fake_claude.turn = med_turn(med("Vitamin D3", dosage=2000))
    data = client.post(MEDS, json=convo("vitamin d 2000 daily")).json()
    assert data["incomplete"] == [{"name": "Vitamin D3", "missing": ["unit"]}]


def test_unknown_route_and_prescribed_get_shared_defaults(fake_claude):
    fake_claude.turn = med_turn(med("Atorvastatin", route=None, prescribed=None))
    data = client.post(MEDS, json=convo("atorvastatin daily")).json()
    assert data["medications"][0]["route"] == "oral"
    assert data["medications"][0]["prescribed"] is True


def test_no_medications_is_a_valid_answer(fake_claude):
    fake_claude.turn = med_turn(done=True)
    data = client.post(MEDS, json=convo("I don't take anything")).json()
    assert data["medications"] == [] and data["ready_for_prediction"] is True


def test_duplicate_medications_are_collapsed(fake_claude):
    fake_claude.turn = med_turn(med("Lisinopril"), med("lisinopril "))
    assert len(client.post(MEDS, json=convo("lisinopril")).json()["medications"]) == 1


def test_medication_output_fits_demographic():
    # The whole point: chat output drops straight into the ML layer's input model
    from shared import Demographic

    meds = [med("Lisinopril", dosage=10, unit="mg")]
    result = medication_bot._validate(medication_bot.ExtractedMedication(**meds[0]))
    Demographic(age=40, sex="female", weight=150, blood_pressure="normal",
                smoking_status="never", medications=[result])


def test_profile_medications_seed_the_prompt(fake_claude):
    fake_claude.turn = med_turn(med("Lisinopril", dosage=10, unit="mg"), done=True)
    body = {**convo("remove the ibuprofen"), "current_medications": ["Lisinopril 10 mg, once daily", " Ibuprofen "]}
    data = client.post(MEDS, json=body).json()
    system = fake_claude.systems[0]
    assert "- Lisinopril 10 mg, once daily" in system and "- Ibuprofen\n" in system
    assert [m["name"] for m in data["medications"]] == ["Lisinopril"]


def test_without_profile_medications_the_base_prompt_is_used(fake_claude):
    fake_claude.turn = med_turn()
    client.post(MEDS, json={**convo("hi"), "current_medications": ["  "]})
    assert fake_claude.systems == [medication_bot.SYSTEM_PROMPT]


def test_too_many_profile_medications_is_422(fake_claude):
    body = {**convo("hi"), "current_medications": [f"Drug {i}" for i in range(51)]}
    assert client.post(MEDS, json=body).status_code == 422


# ---------------------------------------------------------------------------
# Request validation (shared by both endpoints)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url", [SYMPTOMS, MEDS])
@pytest.mark.parametrize(
    "bad_body",
    [
        {"messages": []},
        convo("hi", "hello"),                                   # must end with the user
        {"messages": [{"role": "system", "content": "x"}]},     # no system role from clients
        {"messages": [{"role": "user", "content": ""}]},
        {"messages": [{"role": "user", "content": "x" * 2001}]},
        {"messages": [{"role": "assistant", "content": "only a greeting"}]},
    ],
)
def test_invalid_requests_are_422(url, bad_body, fake_claude):
    assert client.post(url, json=bad_body).status_code == 422
    assert fake_claude.calls == []
