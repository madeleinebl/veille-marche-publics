"""Veille concurrentielle — recherche systématique des attributions de marchés publics
remportées par des cabinets concurrents (BOAMP + TED).

Principe :
1. Pour chaque cabinet (config/competitors.json), recherche plein texte de son nom
   sur le BOAMP (données détaillées de l'avis) et sur TED.
2. Seuls les avis d'attribution (résultats de marché) sont retenus.
3. Le nom du cabinet doit être retrouvé dans l'avis (hors homonymes exclus) :
   - « titulaire »  : le nom figure parmi les titulaires extraits de l'avis ;
   - « mentionné »  : le nom figure dans le texte de l'avis d'attribution.
4. Les avis retenus sont ajoutés à la base (même sous le seuil de pertinence)
   avec les champs 'competitors' et 'competitor_evidence'.
"""
import json
from datetime import datetime, timezone

from . import CONFIG_DIR
from .boamp import BoampCollector, parse_record as boamp_parse
from .http import SourceError
from .ted import TedCollector, parse_notice as ted_parse
from .text import find_keywords, normalize


def load_competitors(path=None):
    try:
        with open(path or CONFIG_DIR / "competitors.json", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"enabled": False, "firms": []}


def _clean(text, firm):
    t = normalize(text)
    for ex in firm.get("exclude", []):
        t = t.replace(normalize(ex), " ")
    return t


def firm_in_text(firm, text):
    return bool(find_keywords(_clean(text, firm), firm["patterns"]))


LEGAL_CONTEXT = ["juridique", "juridiques", "avocat", "avocats", "aarpi", "law firm", "legal", "law",
                 "rechtsanwalt", "rechtsberatung", "abogados", "avvocati", "pravni", "prawnego", "pravnich"]


def legal_context(rec, raw_text=""):
    """Le marché doit relever du droit (évite les homonymes : entreprise de nettoyage, éditeur…).
    Vérifié sur le CPV (791…, 7941…, 6617…) ou sur le TITRE de l'avis — pas sur le texte administratif,
    où des mots comme « conseil » ou « tribunal » apparaissent dans tous les avis."""
    if any(str(c).startswith(("791", "7941", "6617")) for c in (rec.get("cpv") or [])):
        return True
    return bool(find_keywords(normalize(rec.get("title")), LEGAL_CONTEXT))


def country_ok(firm, rec):
    """Filtre pays facultatif ('countries' dans config/competitors.json), utile pour les sigles ambigus."""
    cs = firm.get("countries")
    return not cs or (rec.get("country") or "").upper() in cs


def evidence_for(firm, rec, raw_text=""):
    """'titulaire' si le cabinet est parmi les titulaires extraits, 'mentionné' s'il figure dans l'avis, sinon None."""
    if not legal_context(rec, raw_text) or not country_ok(firm, rec):
        return None
    winners = " | ".join(w.get("name", "") for w in (rec.get("winners") or []))
    if winners and firm_in_text(firm, winners):
        return "titulaire"
    body = " ".join(str(x) for x in (rec.get("title"), rec.get("description"), rec.get("lots"), raw_text) if x)
    if firm_in_text(firm, body):
        return "mentionné"
    return None


def tag_notice(n, comp_cfg):
    """Marque une attribution déjà en base si un cabinet suivi y figure. Renvoie True si modifié."""
    if n.get("type") != "award":
        return False
    changed = False
    if n.get("competitors") and not legal_context(n):  # marquage antérieur devenu invalide (homonyme)
        n.pop("competitors", None)
        n.pop("competitor_evidence", None)
        return True
    byname = {f["name"]: f for f in comp_cfg.get("firms", [])}
    bad = [c for c in n.get("competitors") or [] if c in byname and not country_ok(byname[c], n)]
    if bad:
        n["competitors"] = [c for c in n["competitors"] if c not in bad]
        for c in bad:
            n.get("competitor_evidence", {}).pop(c, None)
        if not n["competitors"]:
            n.pop("competitors", None)
            n.pop("competitor_evidence", None)
        changed = True
    for firm in comp_cfg.get("firms", []):
        ev = evidence_for(firm, n)
        if not ev:
            continue
        comps = n.setdefault("competitors", [])
        evd = n.setdefault("competitor_evidence", {})
        if firm["name"] not in comps:
            comps.append(firm["name"])
            changed = True
        if evd.get(firm["name"]) != "titulaire":
            if evd.get(firm["name"]) != ev:
                evd[firm["name"]] = ev
                changed = True
    return changed


class CompetitorWatch:
    name = "Veille concurrentielle"

    def __init__(self, session, cfg, comp_cfg, log):
        self.cfg = cfg
        self.comp = comp_cfg
        self.log = log
        self.boamp = BoampCollector(session, cfg, log)
        self.ted = TedCollector(session, cfg, log)

    def _boamp(self, firm, q, since, fetched_at, out, st):
        rows = self.boamp._search("cpv", q, since)  # recherche plein texte dans les données détaillées de l'avis
        st["boamp_rows"] += len(rows)
        for r in rows:
            rec = boamp_parse(r, fetched_at)
            if not rec or rec["type"] != "award":
                continue
            raw = " ".join(str(r.get(k) or "") for k in ("objet", "donnees"))
            ev = evidence_for(firm, rec, raw)
            if ev:
                self._add(out, rec, firm, ev)

    def _ted(self, firm, q, since, fetched_at, out, st):
        d = since.replace("-", "")
        rows = self.ted._run(f'FT~("{q}") AND publication-date>={d} SORT BY publication-number DESC')
        st["ted_rows"] += len(rows)
        for r in rows:
            rec = ted_parse(r, fetched_at)
            if not rec or rec["type"] != "award":
                continue
            raw = json.dumps(r, ensure_ascii=False)
            if not legal_context(rec, raw) or not country_ok(firm, rec):
                continue
            # TED a trouvé le nom dans le texte intégral de l'avis, même s'il n'est pas dans les champs renvoyés
            self._add(out, rec, firm, evidence_for(firm, rec, raw) or "mentionné")

    @staticmethod
    def _add(out, rec, firm, ev):
        cur = out.get(rec["uid"])
        if cur is None:
            cur = out[rec["uid"]] = rec
            rec["competitors"], rec["competitor_evidence"] = [], {}
            rec.setdefault("matched_queries", [])
        if firm["name"] not in cur["competitors"]:
            cur["competitors"].append(firm["name"])
        if cur["competitor_evidence"].get(firm["name"]) != "titulaire":
            cur["competitor_evidence"][firm["name"]] = ev
        q = "concurrent : " + firm["name"]
        if q not in cur["matched_queries"]:
            cur["matched_queries"].append(q)

    def collect(self, since):
        fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        out, per_firm, errors = {}, {}, []
        for firm in self.comp.get("firms", []):
            st = {"boamp_rows": 0, "ted_rows": 0}
            before = {u for u, r in out.items() if firm["name"] in r["competitors"]}
            for q in firm["queries"]:
                for label, fn in (("BOAMP", self._boamp), ("TED", self._ted)):
                    try:
                        fn(firm, q, since, fetched_at, out, st)
                    except SourceError as e:
                        errors.append(f"{firm['name']} / {label} « {q} » : {e}")
                        self.log(f"Concurrence ⚠ {firm['name']} / {label} : {e}")
            found = {u for u, r in out.items() if firm["name"] in r["competitors"]} - before
            per_firm[firm["name"]] = len(found)
            self.log(f"Concurrence : {firm['name']} — {len(found)} attribution(s) "
                     f"(BOAMP {st['boamp_rows']} / TED {st['ted_rows']} avis examinés)")
        n_queries = 2 * sum(len(f["queries"]) for f in self.comp.get("firms", []))
        if n_queries and len(errors) == n_queries:
            raise SourceError("toutes les recherches concurrentielles ont échoué : " + errors[0])
        return list(out.values()), {"per_firm": per_firm, "errors": errors}
