"""First-pass ranking of likely conditions from the LightGBM model in ml_layer/.

The model file (backend/models/lgbm_model.pkl) isn't in git. If it's missing,
the first prediction trains and saves it (a few seconds); every prediction after
that loads the saved file. To train ahead of time, from backend/:
    python -m ml_layer.train_model
If training fails, rank() returns no candidates and Claude does the work alone.
"""

import logging
import threading
from dataclasses import dataclass, field

from app.prediction.symptom_map import match_symptoms
from shared import ConditionScore

logger = logging.getLogger(__name__)


@dataclass
class Ranking:
    available: bool = False  # False when the model isn't trained or can't load
    candidates: list[ConditionScore] = field(default_factory=list)
    used: list[str] = field(default_factory=list)  # dataset symptoms the ranking is based on
    matched: list[str] = field(default_factory=list)  # reported symptoms the model could use
    unmatched: list[str] = field(default_factory=list)  # reported symptoms the model never saw


# One training run at a time: concurrent first requests wait and reuse the result
_train_lock = threading.Lock()
# Set after a failed training run, so a broken setup doesn't retrain on every request
_training_failed = False


def _load():
    # Only reasons are logged, never symptoms (no health data in logs; see frontend/PROGRESS.md, Privacy)
    global _training_failed
    try:
        from ml_layer import config
        from ml_layer.model import load_model
    except ImportError as e:
        logger.warning("ML layer unavailable, Claude will analyze alone: %s", e)
        return None

    path = config.MODEL_PATH
    try:
        return load_model(path)
    except FileNotFoundError:
        pass

    with _train_lock:
        try:
            return load_model(path)  # trained by another request while this one waited
        except FileNotFoundError:
            pass
        if _training_failed:
            return None
        try:
            from ml_layer.train_model import train_and_save

            logger.warning("No trained model at %s; training one now (first prediction only)", path)
            train_and_save(path)
            logger.info("Model trained and saved to %s", path)
            return load_model(path)
        except Exception:
            _training_failed = True
            logger.exception("Training the ML model failed; Claude will analyze alone until restart")
            return None


def rank(symptoms: list[str], follow_up_answers: dict[str, list[str]], top_k: int = 5) -> Ranking:
    model = _load()
    if model is None:
        return Ranking(unmatched=[s.strip() for s in symptoms if s.strip()])

    from ml_layer.model import top_k_predictions

    m = match_symptoms(symptoms, follow_up_answers, set(model.feature_names_in_))
    candidates = top_k_predictions(m.keys, top_k, model=model) if m.keys else []
    return Ranking(True, candidates, m.keys, m.matched, m.unmatched)
