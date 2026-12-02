"""Diagnostic ponctuel : enregistre quelques avis BRUTS (BOAMP + TED) dans data/_samples/
pour étudier la structure réelle des données. Déclenché seulement si data/_samples/REQUEST existe ;
la demande est supprimée après exécution. Données publiques uniquement."""
import json
from pathlib import Path

from .http import SourceError, request_json

TED_EXTRA = [
    "internal-identifier-proc", "internal-identifier-lot", "procedure-type",
    "selection-criterion-description-lot", "selection-criterion-type-lot", "selection-criterion-name-lot",
    "award-criterion-type-lot", "award-criterion-name-lot", "award-criterion-description-lot",
    "award-criterion-number-weight-lot", "award-criterion-number-lot",
    "duration-period-value-lot", "duration-period-unit-lot", "contract-duration-period-lot",
    "document-url-lot", "submission-url-lot", "buyer-profile", "lot-identifier",
    "estimated-value-lot", "title-proc", "description-proc", "description-lot", "title-lot",
]


def run_if_requested(data_dir, store, cfg, session, log):
    d = Path(data_dir) / "_samples"
    req = d / "REQUEST"
    if not req.exists():
        return
    if "ted-fields" in req.read_text(encoding="utf-8"):
        # liste officielle des champs TED : renvoyée dans le message d'erreur d'un champ inconnu
        r = session.post(cfg["ted"]["endpoint"], json={"query": "publication-number=1-2026",
                         "fields": ["publication-number", "champ-inexistant"], "limit": 1}, timeout=60)
        d.mkdir(parents=True, exist_ok=True)
        (d / "ted_fields.txt").write_text(r.text, encoding="utf-8")
        req.unlink()
        log(f"Diagnostic : liste des champs TED enregistrée (HTTP {r.status_code})")
        return
    log("Diagnostic : enregistrement d'avis bruts dans data/_samples/")
    open_fr = [n for n in store.notices if n.get("type") != "award" and n.get("country") == "FRA"
               and n.get("priority") in ("high", "medium")]
    boamp_ids = [s["source_id"] for n in open_fr for s in n.get("sources", []) if s["source"] == "BOAMP"][:4]
    ted_ids = [s["source_id"] for n in open_fr for s in n.get("sources", []) if s["source"] == "TED"][:4]
    out = {"boamp_ids": boamp_ids, "ted_ids": ted_ids}
    try:
        where = " OR ".join(f'idweb="{i}"' for i in boamp_ids) or 'idweb="none"'
        out["boamp"] = request_json(session, "GET", cfg["boamp"]["endpoint"], params={"where": where, "limit": 10})
    except SourceError as e:
        out["boamp_error"] = str(e)
    q = " OR ".join(f"publication-number={i}" for i in ted_ids) or "publication-number=0-0"
    base = ["publication-number", "notice-title", "notice-type"]
    attempts = []
    fields = base + TED_EXTRA
    for _ in range(len(TED_EXTRA) + 1):
        try:
            res = request_json(session, "POST", cfg["ted"]["endpoint"],
                               json_body={"query": q, "fields": fields, "limit": 10, "scope": "ALL"})
            out["ted"] = res
            out["ted_fields_ok"] = fields
            break
        except SourceError as e:
            msg = str(e)
            attempts.append({"fields": len(fields), "error": msg[:600]})
            bad = [f for f in fields if f in msg and f not in base]
            if not bad:
                bad = [fields[-1]] if fields[-1] not in base else []
            if not bad:
                break
            fields = [f for f in fields if f not in bad]
    out["ted_attempts"] = attempts
    d.mkdir(parents=True, exist_ok=True)
    (d / "raw_samples.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    req.unlink()
    log(f"Diagnostic : BOAMP {len(boamp_ids)} avis, TED {len(ted_ids)} avis, champs TED acceptés : "
        f"{len(out.get('ted_fields_ok') or [])}")
