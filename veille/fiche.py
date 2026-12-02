"""Fiche « Ce qui est demandé / conditions pour postuler », extraite de l'avis officiel.

Formats gérés (vérifiés sur des avis réels) :
- BOAMP « MAPA »      : donnees.MAPA.initial.(duree, conditions, justifications, criteres, renseignements)
- BOAMP « FNSimple »  : donnees.FNSimple.initial.(communication, procedure.capacite*, natureMarche)
- BOAMP « EFORMS »    : donnees.EFORMS.ContractNotice (UBL eForms : ProcurementProject, TenderingTerms…)
- TED Search API      : champs selection-criterion-description-lot, internal-identifier-*, procedure-type, links.pdf

Quand l'avis renvoie aux documents de la consultation (cas fréquent en eForms : « epo-procurement-document »),
la fiche l'indique explicitement plutôt que de laisser un champ vide.
"""
import json
import re
from urllib.parse import urlparse

UNITS = {"MONTH": "mois", "YEAR": "an(s)", "DAY": "jour(s)", "WEEK": "semaine(s)"}
PROC = {"open": "Procédure ouverte", "restricted": "Procédure restreinte", "neg-w-call": "Procédure avec négociation",
        "neg-wo-call": "Procédure négociée sans publicité", "comp-dial": "Dialogue compétitif",
        "innovation": "Partenariat d'innovation", "oth-single": "Autre procédure (une étape)",
        "oth-mult": "Autre procédure (plusieurs étapes)"}
PLATFORMS = [("marches-publics.gouv.fr", "PLACE (marches-publics.gouv.fr)"), ("marches-publics.info", "AWS / marches-publics.info"),
             ("achatpublic", "achatpublic.com"), ("marches-securises", "marches-securises.fr"),
             ("maximilien", "Maximilien"), ("megalis", "Mégalis Bretagne"), ("e-marchespublics", "e-marchespublics.com"),
             ("klekoon", "Klekoon"), ("synapse", "Synapse"), ("omnikles", "Omnikles"), ("ternum", "Ternum BFC"),
             ("projets-achats", "Projets-achats"), ("eu-supply", "EU-Supply"), ("safetender", "Safetender"),
             ("salledesmarches", "Salle des marchés"), ("dematis", "Dematis"), ("atexo", "Atexo")]
DEEP_HINTS = ("consultation", "refpub", "pcslid", "idm=", "id=", "ficheCsl".lower(), "ent_detail", "detail", "dce")


def platform_name(url):
    if not url:
        return None
    u = url.lower()
    for key, name in PLATFORMS:
        if key in u:
            return name
    host = urlparse(url).netloc
    return host[4:] if host.startswith("www.") else host or None


def is_deep_link(url):
    """True si l'adresse ouvre une consultation précise (et non la page d'accueil d'une plateforme)."""
    if not url:
        return False
    p = urlparse(url)
    tail = ((p.path or "").strip("/") + "?" + (p.query or "")).lower()
    return any(h in tail for h in DEEP_HINTS)


def _obj(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return None
    return v


def _walk(o, path=()):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _walk(v, path + (k,))
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v, path)
    else:
        yield path, o


def _txt(v):
    if isinstance(v, dict):
        v = v.get("#text", "")
    return re.sub(r"\s+", " ", str(v or "")).strip()


def _get(d, *keys):
    for k in keys:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def _as_list(v):
    return v if isinstance(v, list) else ([] if v is None else [v])


def _num(v):
    t = _txt(v).replace(" ", "").replace(",", ".")
    try:
        x = float(t)
        return x if 0 < x < 5e10 else None
    except ValueError:
        return None


def _clip(s, n=700):
    s = _txt(s)
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


# ---------------------------------------------------------------- BOAMP
def _mapa(m):
    ini = m.get("initial") or {}
    f = {}
    ref = _get(ini, "renseignements", "idMarche")
    if ref:
        f["reference"] = _txt(ref)
    nb = _get(ini, "duree", "nbMois")
    if nb:
        f["duree"] = f"{_txt(nb)} mois"
    desc = _get(ini, "caracteristiques", "principales")
    if desc:
        f["objet"] = _clip(desc)
    cond = ini.get("conditions") or {}
    if cond.get("formeJuridique"):
        f["groupement"] = _clip(cond["formeJuridique"], 300)
    if cond.get("garanties"):
        f["garanties"] = _clip(cond["garanties"], 300)
    just = ini.get("justifications") or {}
    conds = []
    if isinstance(just, dict):
        for v in just.values():
            for item in _as_list(v):
                t = _clip(item, 400)
                if t and t not in conds:
                    conds.append(t)
    if conds:
        f["conditions"] = conds
    crit = []
    for c in _as_list(_get(ini, "criteres", "criterePondere")):
        if isinstance(c, dict) and c.get("critere"):
            crit.append({"nom": _txt(c["critere"]), "poids": _txt(c.get("criterePCT")) or None})
    autres = _get(ini, "criteres", "critereCDC")
    if not crit and autres is not None:
        f["criteres_dans_dce"] = True
    if crit:
        f["criteres"] = crit
    rens = _get(ini, "renseignements", "rensgComplt")
    if rens:
        m2 = re.search(r"(Pour retrouver cet avis intégral[^\n]*)", str(rens))
        f["acces_dce"] = _clip(m2.group(1) if m2 else rens, 300)
    dl = _get(ini, "delais", "receptionOffres")
    if dl:
        f["date_limite"] = _txt(dl)[:16].replace("T", " à ")
    return f


def _fnsimple(fs):
    ini = fs.get("initial") or {}
    f = {}
    com = ini.get("communication") or {}
    if com.get("identifiantInterne"):
        f["reference"] = _txt(com["identifiantInterne"])
    nat = ini.get("natureMarche") or {}
    if nat.get("dureeMois"):
        f["duree"] = f"{_txt(nat['dureeMois'])} mois"
    if nat.get("description"):
        f["objet"] = _clip(nat["description"])
    proc = ini.get("procedure") or {}
    labels = {"capaciteExercice": "Aptitude à exercer", "capaciteEcoFin": "Capacité économique et financière",
              "capaciteTech": "Capacité technique et professionnelle"}
    conds = [f"{labels[k]} : {_clip(proc[k], 350)}" for k in labels if _txt(proc.get(k))]
    if conds:
        f["conditions"] = conds
    crit = []
    for c in _as_list(_get(ini, "procedure", "criteresAttrib", "criterePondere")) + _as_list(_get(proc, "criteres", "criterePondere")):
        if isinstance(c, dict) and c.get("critere"):
            crit.append({"nom": _txt(c["critere"]), "poids": _txt(c.get("criterePCT")) or None})
    if crit:
        f["criteres"] = crit
    if proc.get("dateReceptionOffres"):
        f["date_limite"] = _txt(proc["dateReceptionOffres"])[:16].replace("T", " à ")
    info = _get(ini, "informComplementaire", "autresInformComplementaire")
    if info:
        f["infos"] = _clip(info, 500)
    return f


def _eforms(cn):
    f = {}
    pp = cn.get("cac:ProcurementProject") or {}
    ref = _txt(_get(pp, "cbc:ID"))
    if ref and not re.fullmatch(r"[0-9a-f-]{36}", ref):
        f["reference"] = ref
    if _get(pp, "cbc:Description"):
        f["objet"] = _clip(_get(pp, "cbc:Description"))
    lots = _as_list(cn.get("cac:ProcurementProjectLot"))
    durees, crit, conds, in_dce = [], [], [], False
    detail = []
    for lot in lots:
        lpp = lot.get("cac:ProcurementProject") or {}
        amt = _get(lpp, "cac:RequestedTenderTotal", "cbc:EstimatedOverallContractAmount")
        val = _num(amt)
        lid = _txt(_get(lot, "cbc:ID"))
        name = _txt(_get(lpp, "cbc:Name"))
        if lid or name:
            detail.append({"id": lid, "titre": _clip(name, 200), "description": _clip(_get(lpp, "cbc:Description"), 300),
                           "valeur": val})
        dm = _get(lpp, "cac:PlannedPeriod", "cbc:DurationMeasure")
        if isinstance(dm, dict) and dm.get("#text"):
            d = f"{dm['#text']} {UNITS.get(dm.get('@unitCode'), dm.get('@unitCode', ''))}".strip()
            if d not in durees:
                durees.append(d)
        tt = lot.get("cac:TenderingTerms") or {}
        dlp = _get(lot, "cac:TenderingProcess", "cac:TenderSubmissionDeadlinePeriod") or {}
        if dlp.get("cbc:EndDate") and not f.get("date_limite"):
            f["date_limite"] = (_txt(dlp["cbc:EndDate"])[:10] + (" à " + _txt(dlp.get("cbc:EndTime"))[:5] if dlp.get("cbc:EndTime") else ""))
        for path, val in _walk(tt.get("cac:AwardingTerms") or {}):
            k = "/".join(path)
            if k.endswith("CalculationExpression/#text") or k.endswith("CalculationExpression"):
                crit.append({"nom": _clip(val, 400), "poids": None})
            elif "SubordinateAwardingCriterion" in k and (k.endswith("cbc:Name/#text") or k.endswith("cbc:Description/#text")):
                crit.append({"nom": _clip(val, 200), "poids": None})
            elif k.endswith("efbc:ParameterNumeric") and crit:
                crit[-1]["poids"] = _txt(val)
        for q in _as_list(tt.get("cac:TendererQualificationRequest")):
            code = _txt(_get(q, "cac:SpecificTendererRequirement", "cbc:TendererRequirementTypeCode"))
            if code == "epo-procurement-document":
                in_dce = True
            desc = _txt(_get(q, "cac:SpecificTendererRequirement", "cbc:Description"))
            if desc and desc not in conds:
                conds.append(_clip(desc, 400))
        for path, val in _walk(tt):
            if path and "SelectionCriteria" in "/".join(path) and "Description" in path[-1] and _txt(val) not in conds:
                conds.append(_clip(val, 400))
    if durees:
        f["duree"] = " / ".join(durees[:3])
    if crit:
        f["criteres"] = crit[:8]
    if conds:
        f["conditions"] = conds[:6]
    if in_dce:
        f["conditions_dans_dce"] = True
        if not crit:
            f["criteres_dans_dce"] = True
    if len(lots) > 1:
        f["nb_lots"] = len(lots)
        if any(d.get("titre") for d in detail):
            f["lots_detail"] = detail[:40]
    tool = None
    for path, val in _walk(cn.get("cac:TenderingProcess") or {}):
        if path and path[-1] == "efbc:AccessToolName":
            tool = _txt(val)
    for lot in lots:
        for path, val in _walk(lot.get("cac:TenderingProcess") or {}):
            if path and path[-1] == "efbc:AccessToolName":
                tool = tool or _txt(val)
    if tool:
        f["outil"] = tool
    return f


def boamp_pdf(idweb, dateparution):
    m = re.match(r"(\d{4})-(\d{2})", dateparution or "")
    if not idweb or not m:
        return None
    return f"https://www.boamp.fr/telechargements/FILES/PDF/{m.group(1)}/{m.group(2)}/{idweb}.pdf"


def from_boamp(r):
    """Fiche à partir d'un enregistrement brut de l'API BOAMP."""
    f = {}
    dn = _obj(r.get("donnees"))
    if isinstance(dn, dict):
        try:
            if "MAPA" in dn:
                f = _mapa(dn["MAPA"])
            elif "FNSimple" in dn:
                f = _fnsimple(dn["FNSimple"])
            elif "EFORMS" in dn:
                cn = dn["EFORMS"].get("ContractNotice") or next(iter(dn["EFORMS"].values()), {})
                if isinstance(cn, dict):
                    f = _eforms(cn)
        except Exception:  # un format inattendu ne doit pas bloquer la collecte
            f = {}
    if r.get("procedure_libelle"):
        f["procedure"] = _txt(r["procedure_libelle"])
    if r.get("datelimitereponse") and not f.get("date_limite"):
        f["date_limite"] = str(r["datelimitereponse"])[:16].replace("T", " à ")
    pdf = boamp_pdf(r.get("idweb"), r.get("dateparution"))
    if pdf:
        f["avis_pdf"] = pdf
    return f


# ---------------------------------------------------------------- TED
def _pick(v):
    if isinstance(v, dict):
        for lg in ("fra", "FRA", "eng", "ENG"):
            if lg in v:
                return _pick(v[lg])
        for x in v.values():
            return _pick(x)
        return ""
    if isinstance(v, list):
        return " ; ".join(x for x in (_pick(i) for i in v) if x)
    return _txt(v)


def from_ted(n):
    f = {}
    sel = n.get("selection-criterion-description-lot")
    if sel:
        items = []
        vals = sel.get("fra") or sel.get("FRA") or next(iter(sel.values()), []) if isinstance(sel, dict) else _as_list(sel)
        for v in _as_list(vals):
            t = _clip(v, 600)
            if t and t not in items:
                items.append(t)
        if items:
            f["conditions"] = items[:5]
    ref = _pick(n.get("internal-identifier-proc")) or ""
    lots = n.get("internal-identifier-lot")
    if ref:
        f["reference"] = ref
    elif isinstance(lots, list) and len(lots) == 1:
        f["reference"] = _txt(lots[0])
    if isinstance(lots, list) and len(lots) > 1:
        f["nb_lots"] = len(lots)
    titles = n.get("title-lot")
    if isinstance(titles, dict):
        titles = titles.get("fra") or titles.get("FRA") or titles.get("eng") or next(iter(titles.values()), [])
    titles = [_txt(t) for t in _as_list(titles)]
    vals = [_num(v) for v in _as_list(n.get("estimated-value-lot"))]
    ids = [_txt(i) for i in _as_list(n.get("identifier-lot") or n.get("lot-identifier"))]
    if len(titles) > 1:
        detail = []
        for i, t in enumerate(titles):
            detail.append({"id": ids[i] if len(ids) == len(titles) else f"Lot {i + 1}", "titre": _clip(t, 200),
                           "valeur": vals[i] if len(vals) == len(titles) else None})
        f["lots_detail"] = detail[:40]
    # critères d'attribution (noms + pondérations quand les listes concordent), durée, groupement, garanties
    def _fr_list(v):
        if isinstance(v, dict):
            v = v.get("fra") or v.get("FRA") or v.get("eng") or next(iter(v.values()), [])
        return [_txt(x) for x in _as_list(v) if _txt(x)]
    names = _fr_list(n.get("award-criterion-name-lot"))
    weights = [_txt(w) for w in _as_list(n.get("award-criterion-number-weight-lot"))]
    if names:
        crit, seen = [], set()
        for i, nm in enumerate(names):
            w = weights[i] if len(weights) == len(names) else None
            key = (nm.lower(), w)
            if key not in seen:
                seen.add(key)
                crit.append({"nom": _clip(nm, 200), "poids": w})
        f["criteres"] = crit[:8]
    dv, du = _as_list(n.get("duration-period-value-lot")), _as_list(n.get("duration-period-unit-lot"))
    if dv:
        unit = UNITS.get(_txt(du[0]).upper(), _txt(du[0]).lower()) if du else ""
        f["duree"] = f"{_txt(dv[0])} {unit}".strip()
    grp = _fr_list(n.get("tenderer-legal-form-description-lot"))
    if grp:
        f["groupement"] = _clip(grp[0], 300)
    gar = _fr_list(n.get("guarantee-required-description-lot"))
    if gar:
        f["garanties"] = _clip(gar[0], 300)
    pt = _pick(n.get("procedure-type"))
    if pt:
        f["procedure"] = PROC.get(pt, pt)
    pdf = (((n.get("links") or {}).get("pdf") or {}).get("FRA"))
    if pdf:
        f["avis_pdf"] = pdf
    return f


def merge(a, b):
    """Complète la fiche a avec b sans écraser ce qui existe déjà."""
    out = dict(a or {})
    for k, v in (b or {}).items():
        if v and not out.get(k):
            out[k] = v
    return out
