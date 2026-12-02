# Évolution du projet de veille des marchés publics

Ce document compare la **première version** de la veille (page publiée sur Claude, mi-novembre 2026) avec le **système actuel** (dépôt GitHub `veille-marche-publics`, décembre 2026), puis retrace les changements dans l'ordre chronologique.

---

## 1. Avant / après en un coup d'œil

| | Première version (V1, page Claude) | Version actuelle (GitHub) |
|---|---|---|
| **Données** | 22 avis saisis à la main à partir de recherches web | **1 355 avis** en base : 1 333 collectés automatiquement sur les API officielles, 22 saisies manuelles reprises de la V1 (dont 3 confirmées depuis par la collecte) |
| **Sources** | Recherche web (délai d'indexation de 48 à 72 h) | **BOAMP** Open Data (DILA) et **TED** Search API v3, sans clé ; PLACE couvert via le BOAMP et TED |
| **Mise à jour** | Tâche planifiée qui relançait des recherches web et réécrivait la page | **GitHub Actions** : collecte chaque jour à 7 h (heure de Paris) et à 13 h 30 en semaine ; chaque collecte rebalaye les 10 derniers jours pour rattraper les avis indexés tardivement |
| **Fiabilité** | Aucun contrôle ; dates et avis parfois erronés | Journal de chaque collecte, alerte e-mail si une source tombe, données conservées en cas de panne, **26 tests automatiques** exécutés avant chaque collecte |
| **Périmètre affiché** | France + Europe | **France** (les avis européens restent collectés mais ne sont plus affichés) |
| **Recherche** | 5 codes CPV de services juridiques | **CPV 79111000 (conseil juridique)** + mots-clés FR/EN par domaine de pratique |
| **Pertinence** | Mots-clés surlignés | **Score de pertinence** par domaine de pratique, avec priorité Haute / Moyenne / Faible. La haute priorité est réservée aux missions juridiques **en droit français**. Affichage par défaut : priorité moyenne et haute |
| **Doublons, rectificatifs, résultats** | Non gérés | Fusion BOAMP ↔ TED d'une même procédure, rectificatifs rattachés à l'avis initial (avec nouvelle échéance), avis de résultat **masqués par défaut** et signalés « RÉSULTAT » |
| **Dossier de consultation** | Lien vers l'avis uniquement | Fiche **« Ce qui est demandé & conditions pour postuler »** (référence, durée, conditions, critères pondérés, groupement, garanties, date limite), bouton **« Ouvrir le DCE »** quand le lien est précis, sinon plateforme + référence à copier, et **avis complet en PDF** |
| **Veille concurrentielle** | Absente | Onglet dédié : **81 attributions** depuis le 1er janvier 2023 pour 15 cabinets suivis |
| **Suivi interne** | Statut et note par avis | Conservés (statut, note) ; exports CSV, Word et PDF |
| **Hébergement** | Page Claude (données figées dans la page) | GitHub Pages (`docs/index.html`), mis à jour à chaque collecte |

---

## 2. Chronologie

### 19 novembre 2026 — passage à un système automatisé
- Création du projet : collecteurs Python **BOAMP** et **TED**, score de pertinence, base JSON avec historique, tableau de bord généré, workflow **GitHub Actions**, README pour non-développeur.
- Reprise des 22 avis de la V1 comme **saisies manuelles** (`data/manual_notices.json`), signalées comme telles.
- Ajout d'un `index.html` à la racine pour GitHub Pages.
- Mise en ligne, puis premiers ajustements : collecte **deux fois par jour**, exports **PDF et Word** en plus du CSV, lien entre avis d'attribution et appel d'offres correspondant, en-tête et barre latérale allégés.

### 20 novembre 2026 — première collecte réelle et recentrage
- **Premier lancement sur GitHub** : 555 avis BOAMP et 1 108 avis TED, sans erreur ; l'avis Bpifrance 26-106060 est confirmé par le BOAMP.
- Recherche limitée au **CPV 79111000** (conseil juridique), les mots-clés restant actifs.
- Avis de **résultat** (attributions, annulations, appels déjà attribués) masqués par défaut et signalés ; avis TED « veat » reclassés en résultats.

### 21 – 26 novembre 2026 — simplification de l'affichage
- Retrait de l'encart « Sources & vérification », du « Suivi interne », du détail du score sous chaque avis, de l'option « Toutes priorités » (défaut : Moyenne et +) et de la carte « Résultats masqués ».
- Retrait de **toute mention du nom du cabinet** dans le tableau de bord, les exports, le README et le code. Les statuts et notes ont été repris automatiquement sous un nouveau nom de stockage.
- Nettoyage du dépôt : suppression de l'ancien zip, de l'ancien tableau de bord et des fichiers Python compilés.

### 1er décembre 2026 — pertinence, périmètre France, veille concurrentielle
- **Haute pertinence réservée au droit français** : acheteur français ou droit français cité dans l'avis. Les avis étrangers sont plafonnés à « Moyenne ».
- Mots-clés retirés de la grille : concessions, dsp, réseau, réseau de chaleur, chaleur, port, contrat de concession, concession, maîtrise d'ouvrage, partenariat public-privé, délégation de service public.
- Retrait des encarts « Alertes personnalisées », « Mots-clés surveillés » et « Répartition par pays », des menus « Toutes origines » et « Priorité », et de l'onglet **Europe**. Périmètre affiché : **France**.
- Libellés plus clairs pour le filtre des résultats (« Résultats des offres : masqués / Afficher / Uniquement ») ; étiquettes de mots-clés masquées, domaines de pratique conservés.
- **Module de veille concurrentielle** : recherche systématique BOAMP + TED des avis d'attribution au nom de chaque cabinet, avec contrôle du contexte juridique (CPV et titre) pour écarter les homonymes, historique depuis le **1er janvier 2023**, et historique refait automatiquement quand on ajoute un cabinet ou qu'on change ses termes de recherche.
- Vérification « BDGS Associés / BDGS Associes » depuis 2023 : aucune attribution trouvée (un homonyme allemand écarté).

### 2 décembre 2026 — accès au dossier de consultation
- Lien vers le **dossier de consultation (DCE)** extrait des données officielles, puis fiabilisé : décodage des adresses, préférence pour le lien le plus précis.
- Six cabinets ajoutés à la veille concurrentielle : A&O Shearman, White & Case, Watson Farley & Williams, Dentons, Norton Rose Fulbright, Reed Smith.
- **Fiche « Ce qui est demandé & conditions pour postuler »** extraite de l'avis officiel. Elle gère les formats BOAMP MAPA, FNSimple et eForms, ainsi que TED.
- Bouton « Ouvrir le DCE » seulement pour un lien précis ; sinon plateforme + référence à copier ; lien vers l'**avis complet en PDF** pour tous les avis.
- Retrait des menus « Toutes échéances » et « Pertinence » ; tableau élargi (page jusqu'à 1 880 px, colonne titre plus large).

---

## 3. Configuration actuelle

- **Codes CPV surveillés** : 79111000 (conseil juridique).
- **Domaines de pratique** (`config/scoring.json`) : Finance & Bancaire ; Project Finance & Infrastructure ; Énergie, Nucléaire & Renouvelables ; Corporate / M&A ; LBO & Private Equity ; Capital Markets & Dette ; Restructuring & Insolvency ; PPP & Concessions ; Construction & Immobilier.
- **Seuils** : Haute ≥ 50 points (avec mission juridique et droit français) ; Moyenne ≥ 36 ; avis sous 10 points non conservés.
- **Cabinets suivis** (`config/competitors.json`, 15) : Jeantet, Gide, August Debouzy, Bredin Prat, Darrois Villey Maillot Brochier, Clifford Chance, Freshfields, BDGS Associés, CMS Francis Lefebvre, A&O Shearman, White & Case, Watson Farley & Williams, Dentons, Norton Rose Fulbright, Reed Smith.
- **Collecte** (`.github/workflows/veille.yml`) : tous les jours à 6 h UTC et à 12 h 30 UTC en semaine.

---

## 4. Limites connues

- Les **MAPA de moins de 90 k€** ne sont pas toujours publiés au BOAMP et peuvent échapper à la collecte.
- Le **dossier de consultation** n'est jamais hébergé dans l'avis : le téléchargement passe par la plateforme de l'acheteur, souvent avec un compte gratuit. Certains avis ne donnent que la page d'accueil de la plateforme.
- **Veille concurrentielle** : les attributions sont marquées « Mentionné » (nom présent dans l'avis d'attribution) ; à vérifier sur l'avis officiel, notamment pour les accords-cadres à plusieurs titulaires. Les marchés gagnés en groupement sous le nom d'un autre mandataire ne sont pas détectés.
- **Statuts et notes** : enregistrés dans le navigateur de chaque utilisateur, pas partagés entre postes.
- Le **score** repose sur les mots présents dans l'avis : un avis rédigé sobrement peut être sous-classé.
