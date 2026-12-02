"""Génère docs/index.html (autonome, données intégrées) et docs/data.json à partir du gabarit."""
import json
from datetime import datetime, timezone

from . import DOCS_DIR, ROOT
from .enrich import build_competition_data

TEMPLATE = ROOT / "dashboard" / "template.html"
MARKER = "/*__VEILLE_DATA__*/null"

DASH_FIELDS = ["id", "origin", "src", "url", "title", "buyer", "country", "pub", "dl", "type", "type_label",
               "cpv", "value", "lots", "family", "procedure_label", "sources", "corrigenda", "last_corrigendum",
               "award_published", "first_seen", "last_seen", "last_changed", "score", "priority", "practices",
               "matched", "why", "breakdown", "has_legal_signal", "manual_note", "matched_queries",
               "dce_url", "dce_kind", "fiche", "winners", "competitors", "competitor_evidence", "criteria", "lot_count", "related_call", "related_award"]

SOURCES_INFO = {
    "BOAMP": {"label": "BOAMP — Open Data DILA", "official": True,
              "url": "https://boamp-datadila.opendatasoft.com/explore/dataset/boamp/",
              "note": "API publique Opendatasoft (licence Etalab 2.0), sans clé. Tous les avis BOAMP, MAPA ≥ 90 k€ inclus."},
    "TED": {"label": "TED — Search API v3 (Office des publications UE)", "official": True,
            "url": "https://api.ted.europa.eu/swagger-ui/index.html",
            "note": "API publique, recherche anonyme sans clé. Avis européens (JOUE S)."},
    "MANUEL": {"label": "Saisie manuelle", "official": False, "url": None,
               "note": "Ajouté à la main dans data/manual_notices.json — non vérifié par une collecte automatique."},
}


def _competitor_watch(runs):
    from .competitors import load_competitors
    comp = load_competitors()
    last = next((r for r in reversed(runs) if r.get("sources", {}).get("Veille concurrentielle")), None)
    oks = [r["sources"]["Veille concurrentielle"].get("since") for r in runs
           if r.get("sources", {}).get("Veille concurrentielle", {}).get("status") in ("ok", "partial")]
    first_ok = {"sources": {"Veille concurrentielle": {"since": min(x for x in oks if x)}}} if any(oks) else None
    info = last["sources"]["Veille concurrentielle"] if last else None
    return {"firms": [f["name"] for f in comp.get("firms", [])],
            "last_run": last["run_id"] if last else None,
            "status": info.get("status") if info else None,
            "since": first_ok["sources"]["Veille concurrentielle"].get("since") if first_ok else None,
            "errors": (info or {}).get("errors", [])[:3]}


def _payload(notices, runs, cfg, scfg):
    collect_runs = [r for r in runs if r.get("mode") == "collect"]
    last = collect_runs[-1] if collect_runs else None
    last_ok = next((r for r in reversed(collect_runs) if r.get("status") in ("ok", "partial")), None)
    has_auto = any(n.get("origin") in ("auto", "manual+auto") for n in notices)
    mode = "live" if (last_ok and has_auto) else ("live-empty" if last_ok else "no-collection-yet")
    slim = []
    for n in notices:
        d = {k: n.get(k) for k in DASH_FIELDS if n.get(k) not in (None, [], "")}
        from .scoring import best_lot
        bl = best_lot(n, scfg)
        if bl:
            d["lot_focus"] = bl
        if n.get("dce_url"):
            from .fiche import is_deep_link, platform_name
            d["dce_deep"] = is_deep_link(n["dce_url"])
            d["dce_platform"] = platform_name(n["dce_url"])
        if n.get("description"):
            d["description"] = n["description"][:700]
        if n.get("changes"):
            d["changes"] = n["changes"][-5:]
        slim.append(d)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_mode": mode,
        "last_run": last,
        "last_success": last_ok,
        "runs": [{k: r.get(k) for k in ("run_id", "status", "duration_s", "since", "totals", "sources", "mode")}
                 for r in collect_runs[-15:]],
        "sources_info": SOURCES_INFO,
        "cpv_legal": cfg["cpv_legal"],
        "cpv_advisory": cfg["cpv_advisory"],
        "scoring": {
            "thresholds": scfg["thresholds"],
            "legal": list(scfg["legal_signal"]["keywords"].keys()),
            "practices": {k: list(v["keywords"].keys()) for k, v in scfg["practices"].items()},
        },
        "notices": slim,
        "competition": build_competition_data(notices),
        "competitor_watch": _competitor_watch(runs),
    }


def build(notices, runs, cfg, scfg, docs_dir=None, template=None):
    docs = docs_dir or DOCS_DIR
    docs.mkdir(parents=True, exist_ok=True)
    payload = _payload(notices, runs, cfg, scfg)
    tpl = (template or TEMPLATE).read_text(encoding="utf-8")
    if MARKER not in tpl:
        raise RuntimeError("Marqueur de données absent du gabarit dashboard/template.html")
    js = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    (docs / "index.html").write_text(tpl.replace(MARKER, js), encoding="utf-8")
    (docs / "data.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    (docs / ".nojekyll").write_text("", encoding="utf-8")
    return docs / "index.html"
