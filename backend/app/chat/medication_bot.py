from typing import Literal
from pydantic import BaseModel, Field, ValidationError
from app.chat.llm import structured_turn
from app.chat.schemas import MedicationChatRequest, MedicationChatResponse, MedicationDraft
from shared import DosageUnit, Frequency, Medication, Route

UnitName = Literal[tuple(u.value for u in DosageUnit)]  # type: ignore[valid-type]
FrequencyName = Literal[tuple(f.value for f in Frequency)]  # type: ignore[valid-type]
RouteName = Literal[tuple(r.value for r in Route)]  # type: ignore[valid-type]

class ExtractedMedication(BaseModel):
    name: str = Field(description="Generic name, properly capitalized, e.g. 'Lisinopril'")
    brand_name: str | None = Field(description="Brand name if the user used one, e.g. 'Tylenol'")
    dosage: float | None = Field(description="Strength per dose as a number; null if unknown")
    unit: UnitName | None
    frequency: FrequencyName | None = Field(description="Null until the user tells you")
    route: RouteName | None
    prescribed: bool | None = Field(description="False for over-the-counter drugs and supplements")


class MedicationTurn(BaseModel):
    reply: str = Field(description="Your next message to the user")
    medications: list[ExtractedMedication] = Field(description="Every medication the user takes, so far")
    done: bool = Field(description="True once the user has confirmed the list is complete")


SYSTEM_PROMPT = f"""You are the medication intake assistant in a symptom-checker app. Through a
short, friendly conversation, build an accurate list of every medication the
user currently takes, so it can be recorded with their health profile. Include
prescriptions, over-the-counter drugs, vitamins and supplements, inhalers,
creams, eye drops and injections.

For each medication, collect:
- name: record the generic name ("Advil" -> name "Ibuprofen", brand_name
  "Advil"). Fix obvious misspellings. If you can't tell which drug they mean,
  ask instead of guessing.
- dosage and unit: the strength per dose (e.g. 10 mg, 2 puffs). Allowed
  units: {", ".join(u.value for u in DosageUnit)}. Always give dosage and unit
  together, or leave both null. It's fine if the user doesn't know.
- frequency, one of: {", ".join(f.value for f in Frequency)}.
  Map their wording ("every morning" -> once daily, "when I need it" -> as
  needed). Leave it null until they tell you; don't assume.
- route, one of: {", ".join(r.value for r in Route)}. Infer the obvious ones
  (pills -> oral, inhaler -> inhaled); ask only if unclear.
- prescribed: false for over-the-counter drugs and supplements.

Rules:
- `medications` is the full current list, re-extracted from the whole
  conversation each turn. Drop anything the user says they stopped taking
  or asks you to remove.
- Ask about one or two medications at a time. Plain, warm language.
- If the user says they take no medications, that's a valid answer.
- When the list looks complete, read it back briefly and ask the user to
  confirm. Set `done` true only after they confirm.
- You are collecting information, not giving advice. If the user asks about
  interactions, side effects, dosing or whether to take something, say you
  can't advise on that here and suggest asking their pharmacist or doctor,
  then continue. Never tell anyone to start, stop or change a medication.
- If the user mentions an overdose, a severe allergic reaction or another
  emergency, tell them to call 911 or Poison Control (1-800-222-1222) now."""


def _validate(draft: ExtractedMedication) -> Medication | MedicationDraft:
    missing = [f for f in ("frequency",) if getattr(draft, f) is None]
    if (draft.dosage is None) != (draft.unit is None):
        missing.append("unit" if draft.unit is None else "dosage")
    if missing:
        return MedicationDraft(name=draft.name, missing=missing)

    try:
        return Medication(
            name=draft.name,
            frequency=draft.frequency,
            dosage=draft.dosage,
            unit=draft.unit,
            route=draft.route or Route.ORAL,
            prescribed=draft.prescribed if draft.prescribed is not None else True,
        )
    except ValidationError as e:
        return MedicationDraft(name=draft.name or "unknown", missing=[str(err["loc"][0]) for err in e.errors()])


def system_prompt(current: list[str]) -> str:
    if not current:
        return SYSTEM_PROMPT
    listed = "\n".join(f"- {m}" for m in current)
    return f"""{SYSTEM_PROMPT}

The user's profile already lists these medications:
{listed}
Start from this list: include each one in `medications` unless the user removes
it, and add anything new. The user may only want to add, remove or change one
entry; once they say the list is right, set `done` true. Don't ask again about
details already listed."""


async def run_turn(request: MedicationChatRequest) -> MedicationChatResponse:
    turn = await structured_turn(system_prompt(request.current_medications), request.messages, MedicationTurn)

    medications: list[Medication] = []
    incomplete: list[MedicationDraft] = []
    seen: set[str] = set()
    for draft in turn.medications:
        key = draft.name.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        result = _validate(draft)
        (medications if isinstance(result, Medication) else incomplete).append(result)

    return MedicationChatResponse(
        reply=turn.reply,
        medications=medications,
        incomplete=incomplete,
        # Incomplete drafts don't block: the user may simply not know the
        # frequency. The app can show them so the user can fix them in their profile.
        ready_for_prediction=turn.done,
    )
