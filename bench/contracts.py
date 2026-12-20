"""Contract arm of part 04 (demo 4.5): five questions on the three SLA contracts, fixed before any run.

Truth: the caps of tests/truth.py (written by hand from the contracts) and the codes of the contracts;
the clause of total refund is read from the text by tests/test_demo_4_5_contracts.py.
Same answer format and same tolerance as the bench of demo 4.4 (score.py).
"""
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
import score  # noqa: E402
import truth  # noqa: E402
from questions import FORMAT  # noqa: E402,F401

QUESTIONS = [
    {"id": "K01", "text": "Quel est le plafond de remboursement partiel du contrat SLA-72H, en pourcentage du revenu brut articles ?"},
    {"id": "K02", "text": "Quel contrat a le plafond de remboursement partiel le plus élevé ? Réponse : le code du contrat."},
    {"id": "K03", "text": "Quel est le délai de traitement des demandes du contrat SLA-4H, en heures ?"},
    {"id": "K04", "text": "Le remboursement total d'une commande est-il soumis au plafond du remboursement partiel ? Réponse : \"oui\" ou \"non\"."},
    {"id": "K05", "text": "Classe les trois contrats du plafond de remboursement partiel le plus bas au plus élevé. Réponse : liste de codes."},
]


def expected() -> dict:
    caps = truth.CAPS
    return {"K01": Decimal(100) * caps["SLA-72H"], "K02": max(caps, key=caps.get), "K03": 4,
            "K04": "non", "K05": sorted(caps, key=caps.get)}


def score_dir(directory: Path) -> dict:
    want = expected()
    out = {}
    for qid in want:
        f = directory / f"{qid}.txt"
        answer = score.extract(f.read_text(encoding="utf-8")) if f.exists() else None
        out[qid] = {"transcript": f.exists(), "answered": answer is not None,
                    "exact": score.equal(answer, want[qid]) if answer is not None else False}
    return out


if __name__ == "__main__":
    import json
    print(json.dumps(score_dir(Path(sys.argv[1])), indent=2, ensure_ascii=False))
