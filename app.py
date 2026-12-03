import html
import io
import math
import os
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

try:
    from supabase import Client, create_client
except ImportError:  # pragma: no cover
    Client = None  # type: ignore
    create_client = None  # type: ignore

try:
    import plotly.graph_objects as go
except ImportError:  # pragma: no cover
    go = None  # type: ignore


NOM_SOLUTION = "Archétype Business Model"
SIGNATURE_SOLUTION = "Éprouver le réalisme sectoriel. Bâtir et valider des Business Plans cohérents."
MENTION_IDENTITE = (
    "Archétype Business Model — Audit de cohérence économique, benchmarks sectoriels & "
    "structuration de Business Plans (PME, ETI & ESS) • Avis expert en amont du comité."
)
SEUIL_POSITIF = 65.0


REFERENTIEL_SECTEURS: Dict[str, Dict[str, Any]] = {
    "Industrie, Atelier & Fabrication B2B": {
        "code_naf_type": "25.11Z / 16.23Z",
        "achats_pct": (32.0, 52.0),
        "mo_pct": (25.0, 40.0),
        "immo_pct": (3.0, 7.0),
        "fg_mkt_pct": (6.0, 13.0),
        "ebe_pct": (7.0, 16.0),
        "ca_par_etp_ke": (110.0, 210.0),
        "ca_par_m2_eur": (1200.0, 3800.0),
        "bfr_jours": (35.0, 75.0),
        "commentaire": "Structure capitalistique exigeante : vigilance sur le coût matières, l'absorption des charges fixes d'atelier, le taux de charge machines et le BFR stocks/clients.",
    },
    "Services B2B, Conseil, Ingénierie & ESN": {
        "code_naf_type": "71.12B / 70.22Z / 62.02A",
        "achats_pct": (5.0, 22.0),
        "mo_pct": (48.0, 68.0),
        "immo_pct": (2.5, 6.0),
        "fg_mkt_pct": (8.0, 16.0),
        "ebe_pct": (8.0, 20.0),
        "ca_par_etp_ke": (95.0, 180.0),
        "ca_par_m2_eur": (4000.0, 12000.0),
        "bfr_jours": (30.0, 65.0),
        "commentaire": "Modèle piloté par le taux de facturation (TJM x taux de staffabilité) et la masse salariale ; le BFR client (DSO 45-60 j) consomme du cash en phase de croissance.",
    },
    "SaaS, Logiciels & Plateformes numériques": {
        "code_naf_type": "58.29C / 62.01Z",
        "achats_pct": (8.0, 22.0),
        "mo_pct": (35.0, 60.0),
        "immo_pct": (1.5, 4.5),
        "fg_mkt_pct": (18.0, 38.0),
        "ebe_pct": (10.0, 30.0),
        "ca_par_etp_ke": (110.0, 260.0),
        "ca_par_m2_eur": (5000.0, 20000.0),
        "bfr_jours": (-45.0, 25.0),
        "commentaire": "Forte marge brute mais coûts d'acquisition (CAC / marketing) et R&D élevés ; BFR souvent favorable si abonnements annuels encaissés d'avance.",
    },
    "Commerce spécialisé, Distribution & CHR": {
        "code_naf_type": "47.78C / 56.10A",
        "achats_pct": (30.0, 62.0),
        "mo_pct": (20.0, 38.0),
        "immo_pct": (6.0, 12.0),
        "fg_mkt_pct": (6.0, 14.0),
        "ebe_pct": (6.0, 15.0),
        "ca_par_etp_ke": (80.0, 190.0),
        "ca_par_m2_eur": (2200.0, 7500.0),
        "bfr_jours": (-20.0, 25.0),
        "commentaire": "Emplacement critique : le taux d'effort immobilier (loyer + charges / CA) ne doit pas dépasser 10-12 % sous peine d'étouffer l'EBE.",
    },
    "BTP, Éco-construction & Rénovation énergétique": {
        "code_naf_type": "43.22B / 41.20A",
        "achats_pct": (35.0, 55.0),
        "mo_pct": (28.0, 42.0),
        "immo_pct": (1.5, 4.0),
        "fg_mkt_pct": (5.0, 11.0),
        "ebe_pct": (5.0, 12.0),
        "ca_par_etp_ke": (105.0, 195.0),
        "ca_par_m2_eur": (1800.0, 6000.0),
        "bfr_jours": (25.0, 65.0),
        "commentaire": "Marges nettes structurellement serrées : forte sensibilité aux dérapages de chantier, à la sous-traitance et aux retenues de garantie / situations de travaux.",
    },
    "ESS — Inclusion par l'emploi (SIAE / Entreprise Adaptée)": {
        "code_naf_type": "88.99B / 38.32Z",
        "achats_pct": (12.0, 35.0),
        "mo_pct": (52.0, 75.0),
        "immo_pct": (4.0, 9.0),
        "fg_mkt_pct": (5.0, 12.0),
        "ebe_pct": (3.0, 10.0),
        "ca_par_etp_ke": (38.0, 85.0),
        "ca_par_m2_eur": (600.0, 2500.0),
        "bfr_jours": (25.0, 65.0),
        "commentaire": "Modèle hybride (chiffre d'affaires commercial + aides aux postes) : productivité par ETP plus faible par mission d'encadrement, vigilance sur les décalages de versement publics.",
    },
    "ESS — Médico-social, Petite Enfance & Handicap": {
        "code_naf_type": "88.91A / 87.30A",
        "achats_pct": (6.0, 16.0),
        "mo_pct": (58.0, 76.0),
        "immo_pct": (7.0, 15.0),
        "fg_mkt_pct": (5.0, 11.0),
        "ebe_pct": (4.0, 12.0),
        "ca_par_etp_ke": (45.0, 85.0),
        "ca_par_m2_eur": (900.0, 2800.0),
        "bfr_jours": (10.0, 50.0),
        "commentaire": "Économie de taux d'occupation (berceaux/lits) et de ratios d'encadrement réglementaires : masse salariale et loyers représentent plus de 75 % des produits.",
    },
    "ESS — Tiers-lieux, Fablabs & Foncières solidaires": {
        "code_naf_type": "68.20B / 82.11Z",
        "achats_pct": (8.0, 22.0),
        "mo_pct": (28.0, 48.0),
        "immo_pct": (15.0, 32.0),
        "fg_mkt_pct": (8.0, 16.0),
        "ebe_pct": (6.0, 18.0),
        "ca_par_etp_ke": (65.0, 140.0),
        "ca_par_m2_eur": (350.0, 1600.0),
        "bfr_jours": (0.0, 45.0),
        "commentaire": "Modèle de taux de remplissage des surfaces et d'animation : forte sensibilité aux charges locatives/fluides et au relais des subventions d'amorçage.",
    },
    "Enseignement supérieur privé, CFA & Formation": {
        "code_naf_type": "85.42Z / 85.59A",
        "achats_pct": (3.0, 12.0),
        "mo_pct": (38.0, 58.0),
        "immo_pct": (6.0, 13.0),
        "fg_mkt_pct": (10.0, 20.0),
        "ebe_pct": (10.0, 26.0),
        "ca_par_etp_ke": (85.0, 165.0),
        "ca_par_m2_eur": (1800.0, 5200.0),
        "bfr_jours": (-35.0, 55.0),
        "commentaire": "Vigilance sur la jauge d'accueil/agréments, le coût d'acquisition par apprenant (10-15 % en lancement), le mix formateurs internes/externes et le BFR OPCO vs frais directs.",
    },
}


def get_secret_or_env(key: str) -> str:
    try:
        if key in st.secrets and st.secrets[key]:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return os.environ.get(key, "").strip()


@st.cache_resource
def init_supabase_client() -> Optional[Any]:
    url = get_secret_or_env("SUPABASE_URL")
    key = get_secret_or_env("SUPABASE_KEY")
    if not url or not key or create_client is None:
        return None
    try:
        return create_client(url, key)
    except Exception:
        return None


def default_dossiers_bm() -> List[Dict[str, Any]]:
    return [
        {
            "id": "bm-industrie-breizh",
            "nom_cible": "SAS Breizh Éco-Menuiserie",
            "typologie": "PME",
            "secteur": "Industrie, Atelier & Fabrication B2B",
            "code_postal": "35500",
            "code_naf": "16.23Z",
            "proposition_valeur": "Fabrication hors-site de menuiseries et façades bois bas-carbone pour promoteurs et collectivités du Grand Ouest.",
            "unites_label": "Chantiers / lots livrés",
            "vol_a1": 85.0,
            "vol_a2": 105.0,
            "vol_a3": 125.0,
            "prix_unitaire_ke": 28.0,
            "taux_chute_pct": 5.0,
            "autres_produits_ke_a3": 80.0,
            "capacite_max_unites": 130.0,
            "surface_m2": 1800.0,
            "etp_a3": 22.0,
            "achats_pct_bp": 41.0,
            "mo_interne_ke_a3": 920.0,
            "mo_externe_ke_a3": 140.0,
            "loyer_immo_ke_a3": 145.0,
            "frais_generaux_ke_a3": 210.0,
            "marketing_comm_ke_a3": 75.0,
            "dotations_amort_ke_a3": 110.0,
            "frais_financiers_ke_a3": 32.0,
            "bfr_jours_bp": 48.0,
            "capex_initial_ke": 450.0,
            "perte_amorcage_ke": 60.0,
            "bfr_initial_declare_ke": 140.0,
            "apport_fondateurs_ke": 150.0,
            "apport_investisseurs_ke": 250.0,
            "quasi_fp_cdc_ke": 150.0,
            "dette_bancaire_ke": 100.0,
            "valo_pre_money_ke": 1200.0,
            # Bancabilité & Rendement investisseur
            "dette_duree_ans": 7,
            "taux_dette_pct": 4.5,
            "garanties_banque": "Garantie Bpifrance / SIAGI + nantissement matériel + blocage CCA associés.",
            "horizon_sortie_ans": 5,
            "multiple_sortie_ebe": 6.5,
            "rendement_annuel_pct": 4.0,
            "mecanisme_rendement_sortie": "Sortie à 5 ans (cession industrielle ou rachat) + dividende prudent conditionné à la trésorerie et au respect des covenants.",
            # Retraitements expert
            "decote_ca_expert_pct": 8.0,
            "recalage_achats_pts": 2.0,
            "recalage_mo_pts": 0.0,
            "recalage_immo_pts": 0.0,
            "recalage_fg_pts": 1.0,
            "bfr_jours_expert": 58.0,
            "preuves_validees": True,
            "nb_red_flags_manuels": 0,
            "nb_vigilances_manuelles": 1,
            "diagnostic_editable": "",
            "recommandations_editables": "",
            "avis_editable": "",
        },
        {
            "id": "bm-ess-siae",
            "nom_cible": "SCIC Réemploi & Logistique Solidaire",
            "typologie": "ESS",
            "secteur": "ESS — Inclusion par l'emploi (SIAE / Entreprise Adaptée)",
            "code_postal": "44000",
            "code_naf": "38.32Z",
            "proposition_valeur": "Collecte, tri, reconditionnement de matériaux du réemploi et logistique urbaine décarbonée en parcours d'insertion.",
            "unites_label": "Tonnes reconditionnées / prestations",
            "vol_a1": 900.0,
            "vol_a2": 1250.0,
            "vol_a3": 1600.0,
            "prix_unitaire_ke": 1.15,
            "taux_chute_pct": 4.0,
            "autres_produits_ke_a3": 420.0,
            "capacite_max_unites": 1500.0,
            "surface_m2": 2200.0,
            "etp_a3": 34.0,
            "achats_pct_bp": 18.0,
            "mo_interne_ke_a3": 1350.0,
            "mo_externe_ke_a3": 45.0,
            "loyer_immo_ke_a3": 165.0,
            "frais_generaux_ke_a3": 135.0,
            "marketing_comm_ke_a3": 30.0,
            "dotations_amort_ke_a3": 65.0,
            "frais_financiers_ke_a3": 18.0,
            "bfr_jours_bp": 20.0,
            "capex_initial_ke": 280.0,
            "perte_amorcage_ke": 80.0,
            "bfr_initial_declare_ke": 60.0,
            "apport_fondateurs_ke": 70.0,
            "apport_investisseurs_ke": 0.0,
            "quasi_fp_cdc_ke": 250.0,
            "dette_bancaire_ke": 100.0,
            "valo_pre_money_ke": 600.0,
            "dette_duree_ans": 7,
            "taux_dette_pct": 3.5,
            "garanties_banque": "Fonds de garantie France Active / CDC + convention d'occupation et aides aux postes sécurisées.",
            "horizon_sortie_ans": 5,
            "multiple_sortie_ebe": 5.0,
            "rendement_annuel_pct": 2.5,
            "mecanisme_rendement_sortie": "Rémunération plafonnée / encadrée ESS ou rachat de titres participatifs / OC selon pacte et statut coopératif.",
            "decote_ca_expert_pct": 10.0,
            "recalage_achats_pts": 0.0,
            "recalage_mo_pts": 2.0,
            "recalage_immo_pts": 0.0,
            "recalage_fg_pts": 1.0,
            "bfr_jours_expert": 45.0,
            "preuves_validees": True,
            "nb_red_flags_manuels": 0,
            "nb_vigilances_manuelles": 2,
            "diagnostic_editable": "",
            "recommandations_editables": "",
            "avis_editable": "",
        },
        {
            "id": "bm-ecole-hybride",
            "nom_cible": "École Supérieure Territoires & Management",
            "typologie": "PME",
            "secteur": "Enseignement supérieur privé, CFA & Formation",
            "code_postal": "35000",
            "code_naf": "85.42Z",
            "proposition_valeur": "École supérieure hybride (RNCP + double diplomation internationale) articulant alternance OPCO, executive education et ancrage territorial.",
            "unites_label": "Apprenants inscrits",
            "vol_a1": 300.0,
            "vol_a2": 400.0,
            "vol_a3": 500.0,
            "prix_unitaire_ke": 7.0,
            "taux_chute_pct": 0.0,
            "autres_produits_ke_a3": 700.0,
            "capacite_max_unites": 450.0,
            "surface_m2": 1200.0,
            "etp_a3": 28.0,
            "achats_pct_bp": 5.0,
            "mo_interne_ke_a3": 1450.0,
            "mo_externe_ke_a3": 350.0,
            "loyer_immo_ke_a3": 220.0,
            "frais_generaux_ke_a3": 480.0,
            "marketing_comm_ke_a3": 700.0,
            "dotations_amort_ke_a3": 90.0,
            "frais_financiers_ke_a3": 20.0,
            "bfr_jours_bp": 10.0,
            "capex_initial_ke": 200.0,
            "perte_amorcage_ke": 300.0,
            "bfr_initial_declare_ke": 100.0,
            "apport_fondateurs_ke": 50.0,
            "apport_investisseurs_ke": 800.0,
            "quasi_fp_cdc_ke": 0.0,
            "dette_bancaire_ke": 300.0,
            "valo_pre_money_ke": 2500.0,
            "dette_duree_ans": 6,
            "taux_dette_pct": 4.5,
            "garanties_banque": "Convention d'usage immobilière SCI + engagements d'apport investisseurs + délégation de créances OPCO.",
            "horizon_sortie_ans": 5,
            "multiple_sortie_ebe": 8.0,
            "rendement_annuel_pct": 5.0,
            "mecanisme_rendement_sortie": "Cession à un groupe d'enseignement supérieur ou fonds à impact à 5 ans + liquidation préférentielle et anti-dilution.",
            "decote_ca_expert_pct": 12.0,
            "recalage_achats_pts": 0.0,
            "recalage_mo_pts": 3.0,
            "recalage_immo_pts": 1.0,
            "recalage_fg_pts": 0.0,
            "bfr_jours_expert": 45.0,
            "preuves_validees": False,
            "nb_red_flags_manuels": 1,
            "nb_vigilances_manuelles": 2,
            "diagnostic_editable": "",
            "recommandations_editables": "",
            "avis_editable": "",
        },
    ]


def load_bm_from_supabase(client: Any) -> Optional[List[Dict[str, Any]]]:
    if client is None:
        return None
    try:
        resp = client.table("business_models").select("*").execute()
        rows = getattr(resp, "data", None)
        if not rows:
            return None
        dossiers: List[Dict[str, Any]] = []
        for r in rows:
            p = r.get("payload")
            if isinstance(p, dict) and p.get("nom_cible"):
                p["id"] = str(r.get("id", p.get("id", f"sb-{len(dossiers)+1}")))
                dossiers.append(p)
        return dossiers if dossiers else None
    except Exception:
        return None


def save_bm_to_supabase(client: Any, dossier: Dict[str, Any], bilan: Dict[str, Any]) -> bool:
    if client is None:
        return False
    row = {
        "nom_cible": dossier["nom_cible"],
        "typologie": dossier["typologie"],
        "secteur": dossier["secteur"],
        "code_naf": dossier["code_naf"],
        "score_pondere": bilan["score_pondere"],
        "statut_evaluation": bilan["statut"],
        "payload": dossier,
        "avis_retenu": bilan["avis_retenu"],
        "updated_at": datetime.utcnow().isoformat(),
    }
    try:
        client.table("business_models").upsert(row, on_conflict="nom_cible").execute()
        return True
    except Exception:
        return False


def render_bandeau_bleu(dossier: Dict[str, Any], bilan: Optional[Dict[str, Any]] = None) -> None:
    nom = html.escape(str(dossier.get("nom_cible", "Dossier")))
    typo = html.escape(str(dossier.get("typologie", "PME")))
    secteur = html.escape(str(dossier.get("secteur", "")))
    naf = html.escape(str(dossier.get("code_naf", "")))
    cp = html.escape(str(dossier.get("code_postal", "")))

    badge_droite = ""
    if bilan is not None:
        score = float(bilan["score_pondere"])
        ecart = float(bilan["ecart_seuil"])
        statut = html.escape(str(bilan["statut"]))
        badge_droite = (
            f'<div style="background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.35); '
            f'border-radius: 10px; padding: 10px 16px; text-align: right; min-width: 185px;">'
            f'<div style="font-size: 22px; font-weight: 800; color: #ffffff; line-height: 1.1;">{score:.1f} / 100</div>'
            f'<div style="font-size: 11.5px; color: #dbeafe; margin-top: 2px;">Écart seuil : <strong>{ecart:+.1f} pt</strong></div>'
            f'<div style="font-size: 11.5px; font-weight: 700; color: #ffffff; margin-top: 4px;">Avis expert : {statut}</div>'
            f'</div>'
        )

    bandeau_html = (
        f'<div style="background: linear-gradient(120deg, #0f294a 0%, #1d4ed8 58%, #2563eb 100%); '
        f'color: #ffffff; padding: 18px 22px; border-radius: 12px; margin-bottom: 16px; '
        f'box-shadow: 0 6px 18px rgba(15, 41, 74, 0.16); display: flex; justify-content: space-between; '
        f'align-items: center; gap: 16px; flex-wrap: wrap;">'
        f'<div style="flex: 1; min-width: 260px;">'
        f'<div style="font-size: 11px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; '
        f'color: #bfdbfe;">{html.escape(NOM_SOLUTION)} • AUDIT DE RÉALISME SECTORIEL &amp; BP</div>'
        f'<div style="font-size: 22px; font-weight: 800; margin: 4px 0 4px 0; color: #ffffff;">'
        f'{nom} <span style="font-size: 14px; font-weight: 500; color: #dbeafe;">({typo})</span></div>'
        f'<div style="font-size: 12px; font-style: italic; color: #eff6ff; margin-bottom: 6px;">'
        f'{html.escape(SIGNATURE_SOLUTION)}</div>'
        f'<div style="font-size: 12px; color: #dbeafe;">'
        f'Secteur : <strong style="color:#ffffff;">{secteur}</strong> • '
        f'NAF : <strong style="color:#ffffff;">{naf}</strong> • '
        f'CP : <strong style="color:#ffffff;">{cp}</strong> • '
        f'Seuil positif : <strong style="color:#ffffff;">{SEUIL_POSITIF:.0f}/100</strong></div>'
        f'</div>'
        f'{badge_droite}'
        f'</div>'
    )
    st.markdown(bandeau_html, unsafe_allow_html=True)


def calculer_annuite_emprunt(capital_ke: float, taux_pct: float, duree_ans: int) -> float:
    if capital_ke <= 0:
        return 0.0
    n = max(1, int(duree_ans))
    r = max(0.0, float(taux_pct)) / 100.0
    if r == 0.0:
        return round(capital_ke / n, 1)
    annuite = capital_ke * (r / (1.0 - ((1.0 + r) ** (-n))))
    return round(annuite, 1)


def calculer_bp_et_retraitements(dossier: Dict[str, Any]) -> Dict[str, Any]:
    prix_ke = float(dossier.get("prix_unitaire_ke", 10.0))
    chute_pct = float(dossier.get("taux_chute_pct", 0.0)) / 100.0
    autres_a3 = float(dossier.get("autres_produits_ke_a3", 0.0))

    vol_a1 = float(dossier.get("vol_a1", 100.0))
    vol_a2 = float(dossier.get("vol_a2", 120.0))
    vol_a3 = float(dossier.get("vol_a3", 150.0))

    ca_a1 = round(vol_a1 * prix_ke * (1.0 - chute_pct) + autres_a3 * 0.6, 1)
    ca_a2 = round(vol_a2 * prix_ke * (1.0 - chute_pct) + autres_a3 * 0.8, 1)
    ca_a3 = round(vol_a3 * prix_ke * (1.0 - chute_pct) + autres_a3, 1)
    ca_a3_safe = max(ca_a3, 1.0)

    achats_pct = float(dossier.get("achats_pct_bp", 25.0))
    achats_ke = round(ca_a3 * (achats_pct / 100.0), 1)
    marge_brute_ke = round(ca_a3 - achats_ke, 1)

    mo_totale_ke = round(float(dossier.get("mo_interne_ke_a3", 500.0)) + float(dossier.get("mo_externe_ke_a3", 0.0)), 1)
    immo_ke = round(float(dossier.get("loyer_immo_ke_a3", 80.0)), 1)
    fg_mkt_ke = round(float(dossier.get("frais_generaux_ke_a3", 100.0)) + float(dossier.get("marketing_comm_ke_a3", 50.0)), 1)

    ebe_bp_ke = round(marge_brute_ke - mo_totale_ke - immo_ke - fg_mkt_ke, 1)
    ebe_bp_pct = round((ebe_bp_ke / ca_a3_safe) * 100.0, 1)

    amort_ke = float(dossier.get("dotations_amort_ke_a3", 50.0))
    fin_ke = float(dossier.get("frais_financiers_ke_a3", 15.0))
    rex_bp_ke = round(ebe_bp_ke - amort_ke, 1)
    avant_impot_bp = rex_bp_ke - fin_ke
    is_bp_ke = round(max(0.0, avant_impot_bp * 0.25), 1) if str(dossier.get("typologie", "PME")) == "PME" else 0.0
    rn_bp_ke = round(avant_impot_bp - is_bp_ke, 1)
    bfr_bp_ke = round(ca_a3 * (float(dossier.get("bfr_jours_bp", 30.0)) / 365.0), 1)

    mo_pct_bp = round((mo_totale_ke / ca_a3_safe) * 100.0, 1)
    immo_pct_bp = round((immo_ke / ca_a3_safe) * 100.0, 1)
    fg_mkt_pct_bp = round((fg_mkt_ke / ca_a3_safe) * 100.0, 1)
    etp_a3 = max(float(dossier.get("etp_a3", 10.0)), 0.5)
    surface_m2 = max(float(dossier.get("surface_m2", 500.0)), 1.0)
    ca_par_etp = round(ca_a3 / etp_a3, 1)
    ca_par_m2 = round((ca_a3 * 1000.0) / surface_m2, 0)

    taux_marge_sur_couts_var = max(0.05, 1.0 - (achats_pct / 100.0) - (float(dossier.get("mo_externe_ke_a3", 0.0)) / ca_a3_safe))
    charges_fixes_bp = (
        float(dossier.get("mo_interne_ke_a3", 500.0))
        + immo_ke
        + fg_mkt_ke
        + amort_ke
        + fin_ke
    )
    point_mort_bp_ke = round(charges_fixes_bp / taux_marge_sur_couts_var, 1)

    # BP Retraité par l'Expert
    decote_exp = float(dossier.get("decote_ca_expert_pct", 0.0)) / 100.0
    ca_exp_a3 = round(ca_a3 * (1.0 - decote_exp), 1)
    ca_exp_safe = max(ca_exp_a3, 1.0)

    achats_pct_exp = min(90.0, max(0.0, achats_pct + float(dossier.get("recalage_achats_pts", 0.0))))
    achats_exp_ke = round(ca_exp_a3 * (achats_pct_exp / 100.0), 1)
    mo_exp_ke = round(mo_totale_ke + ca_exp_a3 * (float(dossier.get("recalage_mo_pts", 0.0)) / 100.0), 1)
    immo_exp_ke = round(immo_ke + ca_exp_a3 * (float(dossier.get("recalage_immo_pts", 0.0)) / 100.0), 1)
    fg_exp_ke = round(fg_mkt_ke + ca_exp_a3 * (float(dossier.get("recalage_fg_pts", 0.0)) / 100.0), 1)

    ebe_exp_ke = round(ca_exp_a3 - achats_exp_ke - mo_exp_ke - immo_exp_ke - fg_exp_ke, 1)
    ebe_exp_pct = round((ebe_exp_ke / ca_exp_safe) * 100.0, 1)
    avant_impot_exp = ebe_exp_ke - amort_ke - fin_ke
    is_exp_ke = round(max(0.0, avant_impot_exp * 0.25), 1) if str(dossier.get("typologie", "PME")) == "PME" else 0.0
    rn_exp_ke = round(avant_impot_exp - is_exp_ke, 1)
    bfr_exp_ke = round(ca_exp_a3 * (float(dossier.get("bfr_jours_expert", 45.0)) / 365.0), 1)

    # Plan de financement & Cap Table (à l'entrée / tour de table)
    emplois_declares = round(
        float(dossier.get("capex_initial_ke", 0.0))
        + float(dossier.get("perte_amorcage_ke", 0.0))
        + float(dossier.get("bfr_initial_declare_ke", 0.0)),
        1,
    )
    emplois_retraites = round(
        float(dossier.get("capex_initial_ke", 0.0))
        + float(dossier.get("perte_amorcage_ke", 0.0))
        + max(float(dossier.get("bfr_initial_declare_ke", 0.0)), bfr_exp_ke * 0.75),
        1,
    )
    ressources_totales = round(
        float(dossier.get("apport_fondateurs_ke", 0.0))
        + float(dossier.get("apport_investisseurs_ke", 0.0))
        + float(dossier.get("quasi_fp_cdc_ke", 0.0))
        + float(dossier.get("dette_bancaire_ke", 0.0)),
        1,
    )
    ecart_financement_bp = round(ressources_totales - emplois_declares, 1)
    ecart_financement_exp = round(ressources_totales - emplois_retraites, 1)

    pre_money = max(0.0, float(dossier.get("valo_pre_money_ke", 1000.0)))
    inv_equity = max(0.0, float(dossier.get("apport_investisseurs_ke", 0.0)))
    post_money_entree = round(pre_money + inv_equity, 1)
    part_investisseur_pct = round((inv_equity / post_money_entree) * 100.0, 2) if post_money_entree > 0 else 0.0

    # Bancabilité (couverture du service de la dette par l'EBE retraité)
    dette_bancaire = max(0.0, float(dossier.get("dette_bancaire_ke", 0.0)))
    dette_duree = max(1, int(dossier.get("dette_duree_ans", 7)))
    taux_dette = max(0.0, float(dossier.get("taux_dette_pct", 4.5)))
    annuite_dette_ke = calculer_annuite_emprunt(dette_bancaire, taux_dette, dette_duree)
    couverture_dette_exp = round(ebe_exp_ke / annuite_dette_ke, 2) if annuite_dette_ke > 0 else 9.9

    # Rendement & sortie investisseur privé à l'horizon choisi
    horizon_sortie = max(1, int(dossier.get("horizon_sortie_ans", 5)))
    mult_ebe = max(1.0, float(dossier.get("multiple_sortie_ebe", 6.0)))
    dette_nette_estimee = max(0.0, dette_bancaire * 0.55)
    # Valeur de sortie prudente basée sur l'EBE retraité x multiple (ou plancher pré-money si EBE négatif)
    valo_sortie_ke = round(max(pre_money * 0.8, ebe_exp_ke * mult_ebe - dette_nette_estimee), 1) if ebe_exp_ke > 0 else round(pre_money * 0.7, 1)

    if inv_equity > 0:
        part_frac = part_investisseur_pct / 100.0
        valeur_part_sortie_ke = round(valo_sortie_ke * part_frac, 1)
        rendement_annuel_frac = max(0.0, float(dossier.get("rendement_annuel_pct", 0.0))) / 100.0
        flux_annuels_inv = inv_equity * rendement_annuel_frac * horizon_sortie
        retour_total_inv_ke = round(valeur_part_sortie_ke + flux_annuels_inv, 1)
        multiple_inv = round(retour_total_inv_ke / inv_equity, 2)
        tri_estime_pct = round(((multiple_inv ** (1.0 / horizon_sortie)) - 1.0) * 100.0, 1) if multiple_inv > 0 else -100.0
    else:
        valeur_part_sortie_ke = 0.0
        retour_total_inv_ke = 0.0
        multiple_inv = 0.0
        tri_estime_pct = 0.0

    return {
        "ca_a1": ca_a1,
        "ca_a2": ca_a2,
        "ca_a3": ca_a3,
        "achats_pct_bp": achats_pct,
        "achats_ke": achats_ke,
        "marge_brute_ke": marge_brute_ke,
        "mo_totale_ke": mo_totale_ke,
        "mo_pct_bp": mo_pct_bp,
        "immo_ke": immo_ke,
        "immo_pct_bp": immo_pct_bp,
        "fg_mkt_ke": fg_mkt_ke,
        "fg_mkt_pct_bp": fg_mkt_pct_bp,
        "ebe_bp_ke": ebe_bp_ke,
        "ebe_bp_pct": ebe_bp_pct,
        "rn_bp_ke": rn_bp_ke,
        "bfr_bp_ke": bfr_bp_ke,
        "point_mort_bp_ke": point_mort_bp_ke,
        "ca_par_etp": ca_par_etp,
        "ca_par_m2": ca_par_m2,
        "ca_exp_a3": ca_exp_a3,
        "ebe_exp_ke": ebe_exp_ke,
        "ebe_exp_pct": ebe_exp_pct,
        "rn_exp_ke": rn_exp_ke,
        "bfr_exp_ke": bfr_exp_ke,
        "emplois_declares": emplois_declares,
        "emplois_retraites": emplois_retraites,
        "ressources_totales": ressources_totales,
        "ecart_financement_bp": ecart_financement_bp,
        "ecart_financement_exp": ecart_financement_exp,
        "pre_money": pre_money,
        "post_money": post_money_entree,
        "part_investisseur_pct": part_investisseur_pct,
        "annuite_dette_ke": annuite_dette_ke,
        "couverture_dette_exp": couverture_dette_exp,
        "horizon_sortie_ans": horizon_sortie,
        "valo_sortie_ke": valo_sortie_ke,
        "valeur_part_sortie_ke": valeur_part_sortie_ke,
        "retour_total_inv_ke": retour_total_inv_ke,
        "multiple_inv": multiple_inv,
        "tri_estime_pct": tri_estime_pct,
    }


def controler_realisme_sectoriel(dossier: Dict[str, Any], calc: Dict[str, Any]) -> Tuple[List[Dict[str, str]], List[str], List[str]]:
    secteur = str(dossier.get("secteur", "Industrie, Atelier & Fabrication B2B"))
    normes = REFERENTIEL_SECTEURS.get(secteur, list(REFERENTIEL_SECTEURS.values())[0])

    controles: List[Dict[str, str]] = []
    red_flags_auto: List[str] = []
    vigilances_auto: List[str] = []

    def jauger(
        poste: str,
        val: float,
        unite: str,
        bornes: Tuple[float, float],
        msg_bas: str,
        msg_haut: str,
        flag_si_ecart_majeur: bool = True,
    ) -> None:
        b_min, b_max = bornes
        largeur = max(5.0, b_max - b_min)
        if b_min <= val <= b_max:
            statut = "✅ Cohérent avec le secteur"
            commentaire = f"Dans la norme sectorielle ({b_min:.0f} à {b_max:.0f} {unite})."
        elif val < b_min:
            ecart = b_min - val
            if flag_si_ecart_majeur and ecart > largeur * 0.45:
                statut = "🚩 Écart majeur (Bas)"
                red_flags_auto.append(f"{poste} ({val:.1f} {unite} vs norme {b_min:.0f}–{b_max:.0f} {unite}) : {msg_bas}")
            else:
                statut = "⚠️ Sous la norme"
                vigilances_auto.append(f"{poste} ({val:.1f} {unite}) : {msg_bas}")
            commentaire = msg_bas
        else:
            ecart = val - b_max
            if flag_si_ecart_majeur and ecart > largeur * 0.45:
                statut = "🚩 Écart majeur (Haut)"
                red_flags_auto.append(f"{poste} ({val:.1f} {unite} vs norme {b_min:.0f}–{b_max:.0f} {unite}) : {msg_haut}")
            else:
                statut = "⚠️ Au-dessus de la norme"
                vigilances_auto.append(f"{poste} ({val:.1f} {unite}) : {msg_haut}")
            commentaire = msg_haut

        controles.append({
            "Poste / Ratio audité": poste,
            "Valeur BP (A3)": f"{val:.1f} {unite}",
            "Norme secteur": f"{b_min:.0f} – {b_max:.0f} {unite}",
            "Diagnostic": statut,
            "Lecture économique": commentaire,
        })

    jauger(
        "Productivité humaine (CA / ETP)",
        calc["ca_par_etp"],
        "k€/ETP",
        normes["ca_par_etp_ke"],
        "Productivité par ETP faible : risque de sur-effectif ou de tarification insuffisante.",
        "CA par ETP très optimiste : vérifier si l'effectif prévu suffit réellement à produire ce volume.",
    )
    jauger(
        "Densité immobilière (CA / m²)",
        calc["ca_par_m2"],
        "€/m²",
        normes["ca_par_m2_eur"],
        "Locaux potentiellement surdimensionnés par rapport au volume d'activité.",
        "CA au m² très élevé : vérifier la saturation physique des locaux / ateliers / salles.",
        flag_si_ecart_majeur=False,
    )

    vol_a3 = float(dossier.get("vol_a3", 0.0))
    cap_max = max(1.0, float(dossier.get("capacite_max_unites", 100.0)))
    if vol_a3 > cap_max:
        dep_pct = ((vol_a3 - cap_max) / cap_max) * 100.0
        red_flags_auto.append(
            f"Plafond physique / réglementaire dépassé en A3 : {vol_a3:.0f} unités projetées pour une capacité max actuelle de {cap_max:.0f} (+{dep_pct:.0f} %) sans nouveau site/agrément."
        )
        controles.append({
            "Poste / Ratio audité": "Jauge physique / agrément max",
            "Valeur BP (A3)": f"{vol_a3:.0f} u.",
            "Norme secteur": f"Max {cap_max:.0f} u.",
            "Diagnostic": "🚩 Plafond dépassé",
            "Lecture économique": "Croissance incompatible avec la jauge actuelle (locaux, machines ou agrément).",
        })
    else:
        taux_occ = (vol_a3 / cap_max) * 100.0
        controles.append({
            "Poste / Ratio audité": "Jauge physique / agrément max",
            "Valeur BP (A3)": f"{vol_a3:.0f} u. ({taux_occ:.0f}%)",
            "Norme secteur": f"Max {cap_max:.0f} u.",
            "Diagnostic": "✅ Capacité suffisante",
            "Lecture économique": f"Taux d'utilisation de la capacité actuelle à {taux_occ:.0f} % en A3.",
        })

    jauger(
        "Achats & coûts directs matières",
        calc["achats_pct_bp"],
        "% CA",
        normes["achats_pct"],
        "Achats très bas (marge brute optimiste) : vérifier qu'aucun coût direct de production/prestation n'est omis.",
        "Poids des achats élevé : marge brute sous pression face aux standards du secteur.",
    )
    jauger(
        "Coût de la Main-d'Œuvre (MO totale)",
        calc["mo_pct_bp"],
        "% CA",
        normes["mo_pct"],
        "Masse salariale sous-évaluée pour ce secteur : vérifier les salaires chargés, l'encadrement et le recrutement.",
        "Poids de la MO très lourd : risque d'effet ciseau sur la rentabilité si les tarifs ne suivent pas.",
    )
    jauger(
        "Coût de l'Immobilier (loyers & charges)",
        calc["immo_pct_bp"],
        "% CA",
        normes["immo_pct"],
        "Coût immobilier très bas : vérifier si les loyers sont aux conditions de marché et incluent les fluides/travaux.",
        "Taux d'effort immobilier lourd : vérifier le poids des baux (ou loyers SCI) sur l'exploitation.",
    )
    jauger(
        "Frais généraux & Marketing/Acquisition",
        calc["fg_mkt_pct_bp"],
        "% CA",
        normes["fg_mkt_pct"],
        "Frais généraux / marketing bas : attention à ne pas sous-estimer le coût d'acquisition client et les assurances/IT.",
        "Frais de structure et d'acquisition élevés : vérifier le retour sur investissement commercial.",
        flag_si_ecart_majeur=False,
    )
    jauger(
        "Rentabilité d'exploitation (EBE / EBITDA)",
        calc["ebe_bp_pct"],
        "% CA",
        normes["ebe_pct"],
        "Rentabilité d'exploitation fragile ou déficitaire par rapport au secteur.",
        "Marge d'EBE très supérieure aux standards du secteur : exiger la preuve des économies d'échelle ou du pricing power.",
    )
    jauger(
        "Besoin en Fonds de Roulement (BFR)",
        float(dossier.get("bfr_jours_bp", 30.0)),
        "j. CA",
        normes["bfr_jours"],
        "BFR annoncé très optimiste par rapport aux délais d'encaissement habituels du secteur (clients B2B, OPCO, public).",
        "Cycle d'exploitation très consommateur de trésorerie.",
    )

    # Contrôle bancabilité (couverture annuité emprunt par EBE retraité)
    if float(dossier.get("dette_bancaire_ke", 0.0)) > 0:
        if calc["couverture_dette_exp"] < 1.15:
            red_flags_auto.append(
                f"Bancabilité fragile : couverture de la dette ({calc['couverture_dette_exp']:.2f}x l'annuité de {calc['annuite_dette_ke']:.0f} k€) insuffisante après retraitement."
            )
        elif calc["couverture_dette_exp"] < 1.45:
            vigilances_auto.append(
                f"Couverture de la dette resserrée ({calc['couverture_dette_exp']:.2f}x) : surveiller la capacité de remboursement en cas d'aléa."
            )

    # Contrôle rendement / sortie investisseur privé
    if float(dossier.get("apport_investisseurs_ke", 0.0)) > 0 and str(dossier.get("typologie", "PME")) == "PME":
        if calc["multiple_inv"] < 1.2:
            red_flags_auto.append(
                f"Rendement investisseur insuffisant à {calc['horizon_sortie_ans']} ans ({calc['multiple_inv']:.2f}x / TRI {calc['tri_estime_pct']:.1f} %) : risque de blocage de l'entrée en capital."
            )
        elif calc["tri_estime_pct"] < 12.0:
            vigilances_auto.append(
                f"TRI estimé modéré ({calc['tri_estime_pct']:.1f} % sur {calc['horizon_sortie_ans']} ans) au regard du risque en fonds propres."
            )

    if calc["ecart_financement_bp"] < -0.5:
        red_flags_auto.append(
            f"Plan de financement déséquilibré : il manque {abs(calc['ecart_financement_bp']):.0f} k€ de ressources dès le BP initial."
        )
    elif calc["ecart_financement_exp"] < -0.5:
        vigilances_auto.append(
            f"Impasse de trésorerie après retraitement du BFR expert : déficit de financement estimé à {abs(calc['ecart_financement_exp']):.0f} k€."
        )

    return controles, red_flags_auto, vigilances_auto


def evaluer_bm_complet(dossier: Dict[str, Any]) -> Dict[str, Any]:
    calc = calculer_bp_et_retraitements(dossier)
    controles, red_flags_auto, vigilances_auto = controler_realisme_sectoriel(dossier, calc)

    nb_rf_total = len(red_flags_auto) + int(dossier.get("nb_red_flags_manuels", 0))
    nb_vig_total = len(vigilances_auto) + int(dossier.get("nb_vigilances_manuelles", 0))
    preuves_ok = bool(dossier.get("preuves_validees", True))

    axe_marche_ap = 82.0
    axe_marche_pond = max(30.0, 80.0 - float(dossier.get("decote_ca_expert_pct", 0.0)) * 1.6 - (15.0 if float(dossier.get("vol_a3", 0)) > float(dossier.get("capacite_max_unites", 100)) else 0.0))

    axe_couts_ap = 84.0
    somme_recalages = (
        abs(float(dossier.get("recalage_achats_pts", 0.0)))
        + abs(float(dossier.get("recalage_mo_pts", 0.0)))
        + abs(float(dossier.get("recalage_immo_pts", 0.0)))
        + abs(float(dossier.get("recalage_fg_pts", 0.0)))
    )
    axe_couts_pond = max(25.0, 82.0 - somme_recalages * 4.0 - len(red_flags_auto) * 6.0)

    axe_ebe_ap = min(95.0, max(35.0, 60.0 + calc["ebe_bp_pct"] * 1.2))
    axe_ebe_pond = min(92.0, max(20.0, 52.0 + calc["ebe_exp_pct"] * 1.5))

    ecart_bfr_j = abs(float(dossier.get("bfr_jours_expert", 45.0)) - float(dossier.get("bfr_jours_bp", 30.0)))
    axe_cash_ap = 85.0 if calc["ecart_financement_bp"] >= 0 else 45.0
    axe_cash_pond = max(20.0, (78.0 if calc["ecart_financement_exp"] >= 0 else 42.0) - ecart_bfr_j * 0.5)

    axe_preuves_ap = 85.0
    axe_preuves_pond = 78.0 if preuves_ok else 48.0

    score_brut = round((axe_marche_pond + axe_couts_pond + axe_ebe_pond + axe_cash_pond) / 4.0 + 6.0, 1)
    score_brut = min(92.0, max(35.0, score_brut))

    retenue_preuves = 0.0 if preuves_ok else 8.0
    retenue_rf = round(nb_rf_total * 9.0, 1)
    retenue_vig = round(min(12.0, nb_vig_total * 2.0), 1)
    total_retenues = round(retenue_preuves + retenue_rf + retenue_vig, 1)

    score_pondere = round(max(0.0, min(100.0, score_brut - total_retenues)), 1)
    ecart_seuil = round(score_pondere - SEUIL_POSITIF, 1)

    explication_note = (
        f"Note pondérée (et non une moyenne simple des axes) : base économique {score_brut:.1f}/100 "
        f"- retenues ciblées {total_retenues:.1f} pt (Red Flags sectoriels/financiers : -{retenue_rf:.1f}, "
        f"vigilances : -{retenue_vig:.1f}, preuves : -{retenue_preuves:.1f}) = {score_pondere:.1f}/100."
    )

    conditions_liste = [
        {
            "libelle": f"Note pondérée supérieure ou égale à {SEUIL_POSITIF:.0f}/100",
            "validee": score_pondere >= SEUIL_POSITIF,
            "detail": f"{score_pondere:.1f}/100 ({ecart_seuil:+.1f} pt vs seuil)",
        },
        {
            "libelle": "Absence de Red Flag sectoriel ou financier bloquant",
            "validee": nb_rf_total == 0,
            "detail": "Aucun Red Flag bloquant" if nb_rf_total == 0 else f"{nb_rf_total} Red Flag(s) détecté(s)",
        },
        {
            "libelle": "EBE retraité positif, service de la dette couvert et financement bouclé",
            "validee": calc["ebe_exp_ke"] > 0 and calc["couverture_dette_exp"] >= 1.15 and calc["ecart_financement_exp"] >= -0.5,
            "detail": f"EBE retraité A3 : {calc['ebe_exp_ke']:.0f} k€ | Couverture dette : {calc['couverture_dette_exp']:.2f}x | Solde financement : {calc['ecart_financement_exp']:+.0f} k€",
        },
        {
            "libelle": "Pièces justificatives (devis, baux, carnet, historiques) validées",
            "validee": preuves_ok,
            "detail": "Socle probant validé" if preuves_ok else "Hypothèses encore déclaratives à documenter",
        },
    ]

    toutes_cond_ok = all(c["validee"] for c in conditions_liste)
    if toutes_cond_ok and nb_vig_total <= 1:
        statut = "Positif"
        niveau = "success"
    elif score_pondere >= SEUIL_POSITIF and nb_rf_total == 0 and preuves_ok:
        statut = "Positif sous condition"
        niveau = "warning"
    elif score_pondere >= 45.0:
        statut = "Vigilance / À retraiter"
        niveau = "warning"
    else:
        statut = "Défavorable / Irréaliste"
        niveau = "error"

    axes = [
        "Traction & Capacité",
        "Réalisme des coûts",
        "EBE vs Secteur",
        "BFR & Financement",
        "Preuves du BP",
        "Note globale",
    ]
    valeurs_apriori = [
        round(axe_marche_ap, 1),
        round(axe_couts_ap, 1),
        round(axe_ebe_ap, 1),
        round(axe_cash_ap, 1),
        round(axe_preuves_ap, 1),
        round(min(95.0, (axe_marche_ap + axe_couts_ap + axe_ebe_ap + axe_cash_ap) / 4.0), 1),
    ]
    valeurs_ponderees = [
        round(axe_marche_pond, 1),
        round(axe_couts_pond, 1),
        round(axe_ebe_pond, 1),
        round(axe_cash_pond, 1),
        round(axe_preuves_pond, 1),
        score_pondere,
    ]
    radar = {
        "axes": axes,
        "valeurs_a_priori": valeurs_apriori,
        "valeurs_ponderees": valeurs_ponderees,
        "seuil_reference": [SEUIL_POSITIF] * len(axes),
    }

    secteur_nom = dossier.get("secteur", "")
    bancabilite_ligne = (
        f"- Bancabilité & Rendement : annuité dette estimée à {calc['annuite_dette_ke']:.0f} k€/an "
        f"(couverture par EBE retraité : {calc['couverture_dette_exp']:.2f}x ; garanties : {dossier.get('garanties_banque', 'à préciser')}). "
        f"Post-money à l'entrée (T0) : {calc['post_money']:.0f} k€ (part investisseur : {calc['part_investisseur_pct']:.2f} %) ; "
        f"à horizon {calc['horizon_sortie_ans']} ans, valeur de sortie prudente estimée à {calc['valo_sortie_ke']:.0f} k€ "
        f"(multiple {calc['multiple_inv']:.2f}x, TRI estimé {calc['tri_estime_pct']:.1f} %)."
    )
    diag_defaut = (
        f"- Secteur de référence : {secteur_nom} (NAF {dossier.get('code_naf', '')}).\n"
        f"- Chiffre d'affaires & Capacités : CA projeté à horizon A3 de {calc['ca_a3']:.0f} k€ "
        f"(productivité de {calc['ca_par_etp']:.0f} k€/ETP et densité de {calc['ca_par_m2']:.0f} €/m²). "
        f"Après décote prudente expert de {float(dossier.get('decote_ca_expert_pct', 0.0)):.0f} %, le CA retenu ressort à {calc['ca_exp_a3']:.0f} k€.\n"
        f"- Structure des coûts vs Secteur : Achats à {calc['achats_pct_bp']:.1f} % du CA, Main-d'œuvre totale à {calc['mo_pct_bp']:.1f} % du CA, "
        f"Immobilier (loyers/charges) à {calc['immo_pct_bp']:.1f} % du CA et Frais généraux + Marketing à {calc['fg_mkt_pct_bp']:.1f} % du CA.\n"
        f"- Rentabilité & Point mort : EBE affiché de {calc['ebe_bp_ke']:.0f} k€ ({calc['ebe_bp_pct']:.1f} %) contre un EBE retraité expert "
        f"de {calc['ebe_exp_ke']:.0f} k€ ({calc['ebe_exp_pct']:.1f} %). Point mort estimé à {calc['point_mort_bp_ke']:.0f} k€.\n"
        f"- BFR & Financement : BFR retraité à {calc['bfr_exp_ke']:.0f} k€ (contre {calc['bfr_bp_ke']:.0f} k€ affiché) ; "
        f"solde Emplois/Ressources retraité de {calc['ecart_financement_exp']:+.0f} k€.\n"
        f"{bancabilite_ligne}"
    )

    lignes_recos = []
    if red_flags_auto:
        lignes_recos.append(
            f"- [Correction impérative du BP] Lever les {len(red_flags_auto)} écart(s) majeur(s) / alerte(s) de bancabilité ou rendement avant engagement "
            f"| À court terme si non suivi : dérapage rapide de la marge, impasse de trésorerie ou blocage du tour de table "
            f"| Pour l'avis expert : maintien d'une réserve bloquante en amont du comité."
        )
    if calc["ecart_financement_exp"] < 0:
        lignes_recos.append(
            f"- [Calibrage du tour de table] Rehausser les ressources de {abs(calc['ecart_financement_exp']):.0f} k€ (fonds propres, quasi-fonds propres ou ligne BFR) "
            f"| À court terme si non suivi : tension de trésorerie dès la montée en charge "
            f"| Pour l'avis expert : condition suspensive de bouclage intégral du plan de financement."
        )
    if not preuves_ok:
        lignes_recos.append(
            "- [Socle probatoire] Obtenir les pièces datées (baux/conventions SCI, devis CapEx, grille salariale chargée, carnet/commandes, pacte/garanties) "
            "| À court terme si non suivi : fragilité des hypothèses d'exploitation "
            "| Pour l'avis expert : différé de validation définitive."
        )
    lignes_recos.append(
        "- [Pilotage mensuel] Instaurer un suivi mensuel du point mort, du coût d'acquisition, de la masse salariale (% CA), de la couverture de dette et du BFR réel "
        "| À court terme si non suivi : détection tardive d'un effet ciseau "
        "| Pour l'avis expert : clause de reporting trimestriel recommandée."
    )
    recos_defaut = "\n".join(lignes_recos)

    diag_retenu = str(dossier.get("diagnostic_editable") or "").strip() or diag_defaut
    recos_retenues = str(dossier.get("recommandations_editables") or "").strip() or recos_defaut

    rf_texte = " ; ".join(red_flags_auto) if red_flags_auto else "Aucun Red Flag sectoriel ou arithmétique automatique."
    vig_texte = " ; ".join(vigilances_auto) if vigilances_auto else "Points de vigilance contenus."

    avis_defaut = (
        f"{NOM_SOLUTION} — AVIS EXPERT SUR LE BUSINESS MODEL (EN AMONT DU COMITÉ)\n"
        f"Dossier : {dossier.get('nom_cible')} ({dossier.get('typologie')}) — Secteur : {secteur_nom}\n"
        f"Orientation d'avis expert : « {statut} » — Note pondérée : {score_pondere:.1f}/100 "
        f"({ecart_seuil:+.1f} pt face au seuil positif de {SEUIL_POSITIF:.0f}/100).\n"
        f"Précision méthodologique : {explication_note}\n\n"
        f"1. Diagnostic de réalisme sectoriel, bancabilité et rendement :\n{diag_retenu}\n\n"
        f"2. Red Flags relevés : {rf_texte}\n"
        f"3. Points de vigilance : {vig_texte}\n\n"
        f"4. Recommandations et conséquences pour l'avis expert :\n{recos_retenues}\n\n"
        f"{MENTION_IDENTITE}"
    )
    avis_retenu = str(dossier.get("avis_editable") or "").strip() or avis_defaut

    return {
        "calc": calc,
        "controles": controles,
        "red_flags_auto": red_flags_auto,
        "vigilances_auto": vigilances_auto,
        "nb_rf_total": nb_rf_total,
        "nb_vig_total": nb_vig_total,
        "score_pondere": score_pondere,
        "ecart_seuil": ecart_seuil,
        "explication_note": explication_note,
        "statut": statut,
        "niveau": niveau,
        "conditions_liste": conditions_liste,
        "radar": radar,
        "diag_defaut": diag_defaut,
        "recos_defaut": recos_defaut,
        "avis_defaut": avis_defaut,
        "diag_retenu": diag_retenu,
        "recos_retenues": recos_retenues,
        "avis_retenu": avis_retenu,
    }


def build_radar_svg(radar: Dict[str, Any]) -> str:
    axes = radar["axes"]
    val_ap = radar["valeurs_a_priori"]
    val_po = radar["valeurs_ponderees"]
    seuil = radar["seuil_reference"]

    cx, cy, r_max = 285, 195, 105
    n = len(axes)
    pts_ap, pts_po, pts_seuil, elems = [], [], [], []

    for r_frac in (0.25, 0.5, 0.65, 1.0):
        ring = []
        for i in range(n):
            ang = -math.pi / 2 + (2 * math.pi * i / n)
            rr = r_max * r_frac
            ring.append(f"{cx + rr * math.cos(ang):.1f},{cy + rr * math.sin(ang):.1f}")
        is_s = abs(r_frac - 0.65) < 0.01
        dash = ' stroke-dasharray="4,3"' if is_s else ""
        col = "#d97706" if is_s else "#e2e8f0"
        sw = "1.5" if is_s else "1.0"
        elems.append(f'<polygon points="{" ".join(ring)}" fill="none" stroke="{col}" stroke-width="{sw}"{dash} />')

    for i, axe in enumerate(axes):
        ang = -math.pi / 2 + (2 * math.pi * i / n)
        ra = (max(0.0, min(100.0, val_ap[i])) / 100.0) * r_max
        rp = (max(0.0, min(100.0, val_po[i])) / 100.0) * r_max
        rs = (max(0.0, min(100.0, seuil[i])) / 100.0) * r_max

        ax_x, ax_y = cx + ra * math.cos(ang), cy + ra * math.sin(ang)
        px_x, py_y = cx + rp * math.cos(ang), cy + rp * math.sin(ang)
        sx_x, sx_y = cx + rs * math.cos(ang), cy + rs * math.sin(ang)
        ex, ey = cx + r_max * math.cos(ang), cy + r_max * math.sin(ang)
        lx, ly = cx + (r_max + 24) * math.cos(ang), cy + (r_max + 24) * math.sin(ang)

        cos_a = math.cos(ang)
        if cos_a > 0.25:
            anchor = "start"
            lx += 4
        elif cos_a < -0.25:
            anchor = "end"
            lx -= 4
        else:
            anchor = "middle"

        pts_ap.append(f"{ax_x:.1f},{ax_y:.1f}")
        pts_po.append(f"{px_x:.1f},{py_y:.1f}")
        pts_seuil.append(f"{sx_x:.1f},{sx_y:.1f}")

        elems.append(
            f'<line x1="{cx}" y1="{cy}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#cbd5e1" stroke-width="1" />'
            f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="10.5" font-weight="600" text-anchor="{anchor}" fill="#0f172a">'
            f'{html.escape(axe)} (P:{val_po[i]:.0f} / BP:{val_ap[i]:.0f})</text>'
        )

    legende = (
        '<text x="14" y="20" font-size="10.5" fill="#64748b">.. BP Porteur (A priori)</text>'
        '<text x="165" y="20" font-size="10.5" fill="#d97706">- - Seuil attendu (65 %)</text>'
        '<text x="325" y="20" font-size="10.5" fill="#1d4ed8" font-weight="700">— BP Retraité / Pondéré Expert</text>'
    )
    return (
        f'<svg viewBox="0 0 570 390" width="100%" height="375" xmlns="http://www.w3.org/2000/svg">'
        f'{legende}{"".join(elems)}'
        f'<polygon points="{" ".join(pts_seuil)}" fill="none" stroke="#d97706" stroke-width="1.5" stroke-dasharray="5,3" />'
        f'<polygon points="{" ".join(pts_ap)}" fill="rgba(100,116,139,0.10)" stroke="#64748b" stroke-width="1.5" stroke-dasharray="2,2" />'
        f'<polygon points="{" ".join(pts_po)}" fill="rgba(29,78,216,0.22)" stroke="#1d4ed8" stroke-width="2.2" />'
        f'</svg>'
    )


def render_radar(radar: Dict[str, Any], nom_cible: str) -> None:
    if go is not None:
        axes = radar["axes"]
        fig = go.Figure()
        fig.add_trace(go.Scatterpolar(
            r=radar["valeurs_a_priori"] + [radar["valeurs_a_priori"][0]],
            theta=axes + [axes[0]],
            fill="none",
            name="BP Porteur (A priori)",
            line=dict(color="#64748b", dash="dot"),
        ))
        fig.add_trace(go.Scatterpolar(
            r=radar["seuil_reference"] + [radar["seuil_reference"][0]],
            theta=axes + [axes[0]],
            fill="none",
            name="Seuil attendu (65 %)",
            line=dict(color="#d97706", dash="dash"),
        ))
        fig.add_trace(go.Scatterpolar(
            r=radar["valeurs_ponderees"] + [radar["valeurs_ponderees"][0]],
            theta=axes + [axes[0]],
            fill="toself",
            name=f"BP Pondéré Expert ({nom_cible})",
            line=dict(color="#1d4ed8"),
        ))
        fig.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
            showlegend=True,
            height=400,
            margin=dict(l=65, r=65, t=35, b=35),
        )
        st.plotly_chart(fig, use_container_width=True)
        return
    st.markdown(build_radar_svg(radar), unsafe_allow_html=True)


def build_excel_bm(dossier: Dict[str, Any], bilan: Dict[str, Any]) -> bytes:
    calc = bilan["calc"]
    output = io.BytesIO()

    df_synth = pd.DataFrame([{
        "Solution": NOM_SOLUTION,
        "Dossier": dossier["nom_cible"],
        "Typologie": dossier["typologie"],
        "Secteur": dossier["secteur"],
        "Note pondérée (/100)": bilan["score_pondere"],
        "Seuil positif (/100)": SEUIL_POSITIF,
        "Avis expert": bilan["statut"],
        "CA A3 BP (k€)": calc["ca_a3"],
        "CA A3 Retraité (k€)": calc["ca_exp_a3"],
        "EBE A3 BP (k€)": calc["ebe_bp_ke"],
        "EBE A3 Retraité (k€)": calc["ebe_exp_ke"],
        "BFR Retraité (k€)": calc["bfr_exp_ke"],
        "Solde Financement Retraité (k€)": calc["ecart_financement_exp"],
        "Annuité dette estimée (k€/an)": calc["annuite_dette_ke"],
        "Couverture dette EBE retraité": calc["couverture_dette_exp"],
        "Post-Money entrée T0 (k€)": calc["post_money"],
        "Horizon sortie (ans)": calc["horizon_sortie_ans"],
        "Valeur sortie estimée (k€)": calc["valo_sortie_ke"],
        "Multiple investisseur (x)": calc["multiple_inv"],
        "TRI estimé (%)": calc["tri_estime_pct"],
    }])
    df_controles = pd.DataFrame(bilan["controles"])
    df_avis = pd.DataFrame([{
        "Diagnostic": bilan["diag_retenu"],
        "Recommandations": bilan["recos_retenues"],
        "Avis expert complet": bilan["avis_retenu"],
    }])

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df_synth.to_excel(writer, sheet_name="Synthese_BM", index=False)
        df_controles.to_excel(writer, sheet_name="Realisme_Sectoriel", index=False)
        df_avis.to_excel(writer, sheet_name="Avis_Expert", index=False)
    output.seek(0)
    return output.getvalue()


def build_tbi_ru_bm_html(dossier: Dict[str, Any], bilan: Dict[str, Any]) -> str:
    calc = bilan["calc"]
    nom = html.escape(str(dossier["nom_cible"]))
    typo = html.escape(str(dossier["typologie"]))
    secteur = html.escape(str(dossier["secteur"]))
    naf = html.escape(str(dossier["code_naf"]))

    rows_ctrl = "".join(
        f"<tr><td><strong>{html.escape(c['Poste / Ratio audité'])}</strong></td>"
        f"<td>{html.escape(c['Valeur BP (A3)'])}</td>"
        f"<td>{html.escape(c['Norme secteur'])}</td>"
        f"<td>{html.escape(c['Diagnostic'])}</td>"
        f"<td>{html.escape(c['Lecture économique'])}</td></tr>"
        for c in bilan["controles"]
    )
    conds_html = "".join(
        f"<li><strong>{'✔' if c['validee'] else '✘'} {html.escape(c['libelle'])}</strong> — {html.escape(c['detail'])}</li>"
        for c in bilan["conditions_liste"]
    )
    avis_html = "<br><br>".join(
        html.escape(b).replace("\n", "<br>") for b in str(bilan["avis_retenu"]).split("\n\n")
    )
    radar_svg = build_radar_svg(bilan["radar"])

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>TBI-RU {html.escape(NOM_SOLUTION)} — {nom}</title>
<style>
  @page {{ size: A4; margin: 12mm; }}
  body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #0f172a; margin: 0; padding: 20px; font-size: 11.5px; line-height: 1.42; }}
  .header {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; background: linear-gradient(120deg, #0f294a 0%, #1d4ed8 58%, #2563eb 100%); color: #fff; border-radius: 10px; padding: 15px 18px; margin-bottom: 14px; }}
  .brand {{ font-size: 10px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #bfdbfe; }}
  h1 {{ margin: 4px 0; font-size: 19px; color: #fff; }}
  .badge {{ background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.35); border-radius: 8px; padding: 9px 14px; text-align: right; min-width: 165px; }}
  .score-big {{ font-size: 22px; font-weight: 800; }}
  .note-expl {{ font-size: 10.5px; background: #f1f5f9; padding: 7px 10px; border-radius: 6px; margin-bottom: 12px; color: #334155; }}
  .grid-2 {{ display: grid; grid-template-columns: 1.1fr 0.9fr; gap: 14px; margin-bottom: 14px; }}
  .box {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px 12px; background: #f8fafc; margin-bottom: 12px; }}
  .box h2 {{ margin: 0 0 7px 0; font-size: 12px; text-transform: uppercase; color: #1e3a8a; border-bottom: 1px solid #e2e8f0; padding-bottom: 4px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 11px; background: #fff; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 5px 7px; text-align: left; vertical-align: top; }}
  th {{ background: #e2e8f0; font-size: 10.5px; text-transform: uppercase; }}
  .footer {{ margin-top: 14px; padding-top: 8px; border-top: 1px solid #e2e8f0; font-size: 10px; color: #64748b; display: flex; justify-content: space-between; }}
</style>
</head>
<body>
  <div class="header">
    <div>
      <div class="brand">{html.escape(NOM_SOLUTION)} • TBI-RU RÉALISME SECTORIEL, BANCABILITÉ &amp; RENDEMENT</div>
      <h1>{nom} <span style="font-weight:400; color:#dbeafe;">({typo} • {secteur})</span></h1>
      <div style="color:#dbeafe;">NAF : <strong>{naf}</strong> • Couverture dette : <strong>{calc['couverture_dette_exp']:.2f}x</strong> • Sortie {calc['horizon_sortie_ans']}a : <strong>{calc['valo_sortie_ke']:.0f} k€ ({calc['multiple_inv']:.2f}x / TRI {calc['tri_estime_pct']:.1f}%)</strong></div>
    </div>
    <div class="badge">
      <div class="score-big">{bilan['score_pondere']:.1f} / 100</div>
      <div>Écart seuil 65 : <strong>{bilan['ecart_seuil']:+.1f} pt</strong></div>
      <div style="font-weight:700; margin-top:3px;">Avis expert : {html.escape(bilan['statut'])}</div>
    </div>
  </div>

  <div class="note-expl">{html.escape(bilan['explication_note'])}</div>

  <div class="grid-2">
    <div class="box">
      <h2>Toile d'araignée (BP Porteur vs Seuil 65% vs BP Pondéré)</h2>
      {radar_svg}
    </div>
    <div class="box">
      <h2>Conditions cumulatives &amp; Repères Financement</h2>
      <ul>{conds_html}</ul>
      <table style="margin-top:10px;">
        <thead><tr><th>Indicateur</th><th>BP / Entrée T0</th><th>Retraité / Horizon {calc['horizon_sortie_ans']}a</th></tr></thead>
        <tbody>
          <tr><td>Chiffre d'affaires A3</td><td>{calc['ca_a3']:.0f} k€</td><td>{calc['ca_exp_a3']:.0f} k€</td></tr>
          <tr><td>EBE / EBITDA A3</td><td>{calc['ebe_bp_ke']:.0f} k€ ({calc['ebe_bp_pct']:.1f}%)</td><td>{calc['ebe_exp_ke']:.0f} k€ ({calc['ebe_exp_pct']:.1f}%)</td></tr>
          <tr><td>Service de la dette / Couverture</td><td>Annuité {calc['annuite_dette_ke']:.0f} k€/an</td><td>Couverture {calc['couverture_dette_exp']:.2f}x</td></tr>
          <tr><td>Valorisation (Entrée T0 vs Sortie)</td><td>Post-money {calc['post_money']:.0f} k€</td><td>Sortie {calc['valo_sortie_ke']:.0f} k€ ({calc['multiple_inv']:.2f}x)</td></tr>
          <tr><td>Solde Financement</td><td>{calc['ecart_financement_bp']:+.0f} k€</td><td>{calc['ecart_financement_exp']:+.0f} k€</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <div class="box" style="background:#fff;">
    <h2>Crash-Test de Réalisme Sectoriel ({secteur})</h2>
    <table>
      <thead><tr><th>Poste / Ratio</th><th>BP (A3)</th><th>Norme Secteur</th><th>Statut</th><th>Lecture économique</th></tr></thead>
      <tbody>{rows_ctrl}</tbody>
    </table>
  </div>

  <div class="box" style="background:#fff;">
    <h2>Avis expert rédigé (en amont du comité)</h2>
    <div>{avis_html}</div>
  </div>

  <div class="footer">
    <span>{html.escape(MENTION_IDENTITE)}</span>
    <span>Généré le {date.today().isoformat()} • Imprimer → Enregistrer en PDF</span>
  </div>
</body>
</html>"""


def ensure_state() -> None:
    if "dossiers_bm" not in st.session_state:
        sb = init_supabase_client()
        loaded = load_bm_from_supabase(sb)
        st.session_state.dossiers_bm = loaded if loaded else default_dossiers_bm()
    if "active_bm_id" not in st.session_state:
        st.session_state.active_bm_id = st.session_state.dossiers_bm[0]["id"]


def get_active_bm() -> Dict[str, Any]:
    for d in st.session_state.dossiers_bm:
        if d["id"] == st.session_state.active_bm_id:
            return d
    return st.session_state.dossiers_bm[0]


def render_sidebar() -> str:
    sb = init_supabase_client()
    st.sidebar.title(NOM_SOLUTION)
    st.sidebar.caption(SIGNATURE_SOLUTION)

    if sb is not None:
        st.sidebar.success("Connecté à Supabase Cloud")
    else:
        st.sidebar.info("Mode Démo Local actif")

    dossiers = st.session_state.dossiers_bm
    labels = {d["id"]: f"{d['nom_cible']} ({d['typologie']})" for d in dossiers}
    sel = st.sidebar.selectbox(
        "Dossier actif",
        options=[d["id"] for d in dossiers],
        format_func=lambda x: labels.get(x, x),
        index=next((i for i, d in enumerate(dossiers) if d["id"] == st.session_state.active_bm_id), 0),
    )
    st.session_state.active_bm_id = sel

    vue = st.sidebar.radio(
        "Navigation",
        options=["Audit & Construction du BM", "Portefeuille multi-secteurs"],
    )

    with st.sidebar.expander("➕ Nouveau Business Model", expanded=False):
        with st.form("new_bm_form"):
            nom = st.text_input("Nom de l'entreprise / projet", placeholder="Ex. SAS Armor Plasturgie")
            typo = st.selectbox("Typologie", options=["PME", "ESS"])
            secteur = st.selectbox("Secteur d'activité", options=list(REFERENTIEL_SECTEURS.keys()))
            cp = st.text_input("Code postal", value="35000")
            submitted = st.form_submit_button("Créer le dossier")
            if submitted and nom.strip():
                ref = REFERENTIEL_SECTEURS[secteur]
                new_id = f"bm-{len(dossiers)+1}-{int(datetime.utcnow().timestamp())}"
                st.session_state.dossiers_bm.append({
                    "id": new_id,
                    "nom_cible": nom.strip(),
                    "typologie": typo,
                    "secteur": secteur,
                    "code_postal": cp.strip() or "35000",
                    "code_naf": ref["code_naf_type"].split("/")[0].strip(),
                    "proposition_valeur": "",
                    "unites_label": "Unités / Contrats vendus",
                    "vol_a1": 80.0,
                    "vol_a2": 100.0,
                    "vol_a3": 120.0,
                    "prix_unitaire_ke": 10.0,
                    "taux_chute_pct": 5.0,
                    "autres_produits_ke_a3": 0.0,
                    "capacite_max_unites": 150.0,
                    "surface_m2": 600.0,
                    "etp_a3": 10.0,
                    "achats_pct_bp": sum(ref["achats_pct"]) / 2.0,
                    "mo_interne_ke_a3": 420.0,
                    "mo_externe_ke_a3": 40.0,
                    "loyer_immo_ke_a3": 55.0,
                    "frais_generaux_ke_a3": 80.0,
                    "marketing_comm_ke_a3": 40.0,
                    "dotations_amort_ke_a3": 35.0,
                    "frais_financiers_ke_a3": 10.0,
                    "bfr_jours_bp": sum(ref["bfr_jours"]) / 2.0,
                    "capex_initial_ke": 150.0,
                    "perte_amorcage_ke": 30.0,
                    "bfr_initial_declare_ke": 70.0,
                    "apport_fondateurs_ke": 60.0,
                    "apport_investisseurs_ke": 100.0,
                    "quasi_fp_cdc_ke": 50.0,
                    "dette_bancaire_ke": 50.0,
                    "valo_pre_money_ke": 800.0,
                    "dette_duree_ans": 7,
                    "taux_dette_pct": 4.5,
                    "garanties_banque": "Garanties / sûretés à préciser",
                    "horizon_sortie_ans": 5,
                    "multiple_sortie_ebe": 6.0,
                    "rendement_annuel_pct": 3.0,
                    "mecanisme_rendement_sortie": "Cession / rachat à horizon + dividendes conditionnés",
                    "decote_ca_expert_pct": 8.0,
                    "recalage_achats_pts": 0.0,
                    "recalage_mo_pts": 0.0,
                    "recalage_immo_pts": 0.0,
                    "recalage_fg_pts": 0.0,
                    "bfr_jours_expert": sum(ref["bfr_jours"]) / 2.0,
                    "preuves_validees": True,
                    "nb_red_flags_manuels": 0,
                    "nb_vigilances_manuelles": 0,
                    "diagnostic_editable": "",
                    "recommandations_editables": "",
                    "avis_editable": "",
                })
                st.session_state.active_bm_id = new_id
                st.rerun()

    st.sidebar.divider()
    st.sidebar.caption(MENTION_IDENTITE)
    return vue


def render_portefeuille() -> None:
    st.markdown(
        f'<div style="background: linear-gradient(120deg, #0f294a 0%, #1d4ed8 58%, #2563eb 100%); '
        f'color:#fff; padding:18px 22px; border-radius:12px; margin-bottom:16px;">'
        f'<div style="font-size:11px; font-weight:700; text-transform:uppercase; color:#bfdbfe;">{html.escape(NOM_SOLUTION)}</div>'
        f'<div style="font-size:22px; font-weight:800; margin:4px 0;">Portefeuille multi-secteurs des Business Models</div>'
        f'<div style="font-size:12px; font-style:italic; color:#eff6ff;">{html.escape(SIGNATURE_SOLUTION)}</div></div>',
        unsafe_allow_html=True,
    )
    rows = []
    for d in st.session_state.dossiers_bm:
        b = evaluer_bm_complet(d)
        c = b["calc"]
        rows.append({
            "Dossier": d["nom_cible"],
            "Typologie": d["typologie"],
            "Secteur": d["secteur"],
            "CA A3 BP (k€)": c["ca_a3"],
            "EBE Retraité (%)": c["ebe_exp_pct"],
            "Couverture dette": f"{c['couverture_dette_exp']:.2f}x",
            "TRI estimé (%)": f"{c['tri_estime_pct']:.1f}%",
            "Red Flags": b["nb_rf_total"],
            "Note pondérée (/100)": b["score_pondere"],
            "Avis expert": b["statut"],
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True)


def render_audit_bm(dossier: Dict[str, Any]) -> None:
    bilan_init = evaluer_bm_complet(dossier)
    render_bandeau_bleu(dossier, bilan_init)

    t1, t2, t3, t4, t5 = st.tabs([
        "1. Secteur, Offre & Volumes",
        "2. Coûts : Achats, MO, Immo, FG",
        "3. Financement, Banques & Rendement",
        "4. Crash-Test Sectoriel & Retraitements",
        "5. Synthèse, Radar & Avis Expert",
    ])

    with t1:
        st.subheader("Positionnement sectoriel, jauge physique et construction du CA")
        c1, c2, c3 = st.columns([1.6, 0.7, 0.7])
        with c1:
            secteurs_list = list(REFERENTIEL_SECTEURS.keys())
            idx_s = secteurs_list.index(dossier["secteur"]) if dossier["secteur"] in secteurs_list else 0
            dossier["secteur"] = st.selectbox("Secteur d'activité (étalon de réalisme)", options=secteurs_list, index=idx_s, key=f"sec_{dossier['id']}")
        with c2:
            dossier["typologie"] = st.selectbox("Typologie", options=["PME", "ESS"], index=0 if dossier["typologie"] == "PME" else 1, key=f"typ_{dossier['id']}")
        with c3:
            dossier["code_naf"] = st.text_input("Code NAF", value=str(dossier["code_naf"]), key=f"naf_{dossier['id']}")

        normes = REFERENTIEL_SECTEURS[dossier["secteur"]]
        st.info(f"**Repère métier ({dossier['secteur']}) :** {normes['commentaire']}")

        dossier["proposition_valeur"] = st.text_area(
            "Proposition de valeur & modèle économique",
            value=str(dossier.get("proposition_valeur", "")),
            height=70,
            key=f"pv_{dossier['id']}",
        )

        col_v1, col_v2, col_v3 = st.columns(3)
        with col_v1:
            dossier["unites_label"] = st.text_input("Unité d'œuvre (volume)", value=str(dossier["unites_label"]), key=f"ul_{dossier['id']}")
            dossier["vol_a1"] = st.number_input("Volume Année 1", min_value=0.0, value=float(dossier["vol_a1"]), step=5.0, key=f"va1_{dossier['id']}")
            dossier["vol_a2"] = st.number_input("Volume Année 2", min_value=0.0, value=float(dossier["vol_a2"]), step=5.0, key=f"va2_{dossier['id']}")
            dossier["vol_a3"] = st.number_input("Volume Année 3 (maturité)", min_value=0.0, value=float(dossier["vol_a3"]), step=5.0, key=f"va3_{dossier['id']}")
        with col_v2:
            dossier["prix_unitaire_ke"] = st.number_input("Prix moyen unitaire HT (en k€)", min_value=0.01, value=float(dossier["prix_unitaire_ke"]), step=0.25, format="%.2f", key=f"pu_{dossier['id']}")
            dossier["taux_chute_pct"] = st.slider("Taux de rupture / attrition / impayés prévu au BP (%)", 0.0, 30.0, float(dossier["taux_chute_pct"]), 0.5, key=f"tc_{dossier['id']}")
            dossier["autres_produits_ke_a3"] = st.number_input("Autres produits / subventions d'exploitation A3 (k€)", min_value=0.0, value=float(dossier["autres_produits_ke_a3"]), step=10.0, key=f"ap_{dossier['id']}")
        with col_v3:
            dossier["capacite_max_unites"] = st.number_input("Capacité physique / agrément max actuel (unités)", min_value=1.0, value=float(dossier["capacite_max_unites"]), step=10.0, key=f"cap_{dossier['id']}")
            dossier["surface_m2"] = st.number_input("Surface totale exploitée (m²)", min_value=10.0, value=float(dossier["surface_m2"]), step=50.0, key=f"surf_{dossier['id']}")
            dossier["etp_a3"] = st.number_input("Effectif total prévu en A3 (ETP)", min_value=0.5, value=float(dossier["etp_a3"]), step=1.0, key=f"etp_{dossier['id']}")

        calc_live = calculer_bp_et_retraitements(dossier)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("CA Année 1", f"{calc_live['ca_a1']:.0f} k€")
        m2.metric("CA Année 2", f"{calc_live['ca_a2']:.0f} k€")
        m3.metric("CA Année 3 (BP)", f"{calc_live['ca_a3']:.0f} k€")
        m4.metric("Productivité A3", f"{calc_live['ca_par_etp']:.0f} k€/ETP")

    with t2:
        st.subheader("Structure des coûts à maturité (Année 3) : Achats, Main-d'œuvre, Immobilier, Frais généraux")
        normes = REFERENTIEL_SECTEURS[dossier["secteur"]]
        c_c1, c_c2 = st.columns(2)
        with c_c1:
            dossier["achats_pct_bp"] = st.slider(
                f"Achats consommés & matières directes (% du CA) — Norme secteur : {normes['achats_pct'][0]:.0f}–{normes['achats_pct'][1]:.0f} %",
                0.0, 85.0, float(dossier["achats_pct_bp"]), 0.5, key=f"ach_{dossier['id']}"
            )
            dossier["mo_interne_ke_a3"] = st.number_input("Masse salariale interne chargée A3 (k€)", min_value=0.0, value=float(dossier["mo_interne_ke_a3"]), step=20.0, key=f"moi_{dossier['id']}")
            dossier["mo_externe_ke_a3"] = st.number_input("Sous-traitance opérationnelle / intervenants externes A3 (k€)", min_value=0.0, value=float(dossier["mo_externe_ke_a3"]), step=10.0, key=f"moe_{dossier['id']}")
            st.caption(f"Norme Main-d'Œuvre totale du secteur : **{normes['mo_pct'][0]:.0f} % à {normes['mo_pct'][1]:.0f} % du CA**.")
        with c_c2:
            dossier["loyer_immo_ke_a3"] = st.number_input(
                f"Coût immobilier annuel A3 : loyers + charges locatives + fluides (k€) — Norme : {normes['immo_pct'][0]:.0f}–{normes['immo_pct'][1]:.0f} % CA",
                min_value=0.0, value=float(dossier["loyer_immo_ke_a3"]), step=5.0, key=f"immo_{dossier['id']}"
            )
            dossier["frais_generaux_ke_a3"] = st.number_input("Frais généraux hors loyers A3 : assurances, IT, compta, déplacements (k€)", min_value=0.0, value=float(dossier["frais_generaux_ke_a3"]), step=10.0, key=f"fg_{dossier['id']}")
            dossier["marketing_comm_ke_a3"] = st.number_input("Budget marketing, communication & acquisition commerciale A3 (k€)", min_value=0.0, value=float(dossier["marketing_comm_ke_a3"]), step=10.0, key=f"mkt_{dossier['id']}")
            col_da, col_ff = st.columns(2)
            with col_da:
                dossier["dotations_amort_ke_a3"] = st.number_input("Dotations amortissements A3 (k€)", min_value=0.0, value=float(dossier["dotations_amort_ke_a3"]), step=5.0, key=f"amo_{dossier['id']}")
            with col_ff:
                dossier["frais_financiers_ke_a3"] = st.number_input("Frais financiers A3 (k€)", min_value=0.0, value=float(dossier["frais_financiers_ke_a3"]), step=2.0, key=f"ff_{dossier['id']}")

        calc_c = calculer_bp_et_retraitements(dossier)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("MO Totale (% CA)", f"{calc_c['mo_pct_bp']:.1f} %", f"Norme {normes['mo_pct'][0]:.0f}-{normes['mo_pct'][1]:.0f}%")
        k2.metric("Immobilier (% CA)", f"{calc_c['immo_pct_bp']:.1f} %", f"Norme {normes['immo_pct'][0]:.0f}-{normes['immo_pct'][1]:.0f}%")
        k3.metric("FG + Marketing (% CA)", f"{calc_c['fg_mkt_pct_bp']:.1f} %", f"Norme {normes['fg_mkt_pct'][0]:.0f}-{normes['fg_mkt_pct'][1]:.0f}%")
        k4.metric("EBE BP A3", f"{calc_c['ebe_bp_ke']:.0f} k€ ({calc_c['ebe_bp_pct']:.1f}%)", f"Point mort : {calc_c['point_mort_bp_ke']:.0f} k€")

    with t3:
        st.subheader("BFR, Équilibre Emplois / Ressources, Bancabilité & Rendement Investisseur")
        normes = REFERENTIEL_SECTEURS[dossier["secteur"]]
        col_f1, col_f2, col_f3 = st.columns(3)
        with col_f1:
            st.markdown("**Emplois initiaux (k€)**")
            dossier["capex_initial_ke"] = st.number_input("Investissements / CapEx initiaux (k€)", min_value=0.0, value=float(dossier["capex_initial_ke"]), step=10.0, key=f"cpx_{dossier['id']}")
            dossier["perte_amorcage_ke"] = st.number_input("Déficit d'amorçage A1 à financer (k€)", min_value=0.0, value=float(dossier["perte_amorcage_ke"]), step=10.0, key=f"pam_{dossier['id']}")
            dossier["bfr_initial_declare_ke"] = st.number_input("Fonds de roulement / BFR inscrit au BP (k€)", min_value=0.0, value=float(dossier["bfr_initial_declare_ke"]), step=10.0, key=f"bfri_{dossier['id']}")
            dossier["bfr_jours_bp"] = st.slider(
                f"BFR implicite annoncé (jours de CA) — Norme secteur : {normes['bfr_jours'][0]:.0f} à {normes['bfr_jours'][1]:.0f} j",
                -60.0, 120.0, float(dossier["bfr_jours_bp"]), 1.0, key=f"bfrj_{dossier['id']}"
            )
        with col_f2:
            st.markdown("**Ressources mobilisées (k€)**")
            dossier["apport_fondateurs_ke"] = st.number_input("Apport numéraire fondateurs / associés (k€)", min_value=0.0, value=float(dossier["apport_fondateurs_ke"]), step=10.0, key=f"apf_{dossier['id']}")
            dossier["apport_investisseurs_ke"] = st.number_input("Entrée au capital investisseurs privés (k€)", min_value=0.0, value=float(dossier["apport_investisseurs_ke"]), step=25.0, key=f"api_{dossier['id']}")
            dossier["quasi_fp_cdc_ke"] = st.number_input("Quasi-fonds propres (CCA, OC, Titres participatifs/asso) (k€)", min_value=0.0, value=float(dossier["quasi_fp_cdc_ke"]), step=25.0, key=f"qfp_{dossier['id']}")
            dossier["dette_bancaire_ke"] = st.number_input("Dette bancaire moyen/long terme (k€)", min_value=0.0, value=float(dossier["dette_bancaire_ke"]), step=25.0, key=f"dbt_{dossier['id']}")
        with col_f3:
            st.markdown("**Entrée au capital (T0) & Preuves**")
            dossier["valo_pre_money_ke"] = st.number_input("Valorisation Pré-Money à l'entrée (k€)", min_value=0.0, value=float(dossier["valo_pre_money_ke"]), step=50.0, key=f"vpm_{dossier['id']}")
            dossier["preuves_validees"] = st.checkbox(
                "Pièces justificatives datées validées (devis, baux, carnet, comptes)",
                value=bool(dossier["preuves_validees"]),
                key=f"prv_{dossier['id']}",
            )
            calc_f = calculer_bp_et_retraitements(dossier)
            st.metric("Post-Money à l'entrée (T0)", f"{calc_f['post_money']:.0f} k€", "Photo à l'entrée")
            st.metric("Quote-part investisseur exacte", f"{calc_f['part_investisseur_pct']:.2f} %")
            st.metric("Solde Emplois/Ressources (BP)", f"{calc_f['ecart_financement_bp']:+.0f} k€")

        st.divider()
        st.markdown("#### Sécurité des prêteurs (Banques) & Rendement des investisseurs privés (Sortie / Flux)")
        b_col1, b_col2 = st.columns(2)
        with b_col1:
            st.markdown("**Côté Banques : remboursement & garanties**")
            c_d1, c_d2 = st.columns(2)
            with c_d1:
                dossier["dette_duree_ans"] = st.number_input("Durée de remboursement (ans)", 1, 20, int(dossier.get("dette_duree_ans", 7)), 1, key=f"dd_{dossier['id']}")
            with c_d2:
                dossier["taux_dette_pct"] = st.number_input("Taux d'intérêt annuel estimé (%)", 0.0, 15.0, float(dossier.get("taux_dette_pct", 4.5)), 0.25, key=f"td_{dossier['id']}")
            dossier["garanties_banque"] = st.text_input(
                "Garanties / sûretés / rang de créance identifiés",
                value=str(dossier.get("garanties_banque", "")),
                key=f"gb_{dossier['id']}",
            )
            calc_b = calculer_bp_et_retraitements(dossier)
            st.metric("Annuité dette estimée", f"{calc_b['annuite_dette_ke']:.0f} k€/an")
            st.metric("Couverture par EBE retraité", f"{calc_b['couverture_dette_exp']:.2f}x", "Cible ≥ 1,25x")

        with b_col2:
            st.markdown("**Côté Investisseurs privés : horizon de sortie, multiple & TRI**")
            c_i1, c_i2, c_i3 = st.columns(3)
            with c_i1:
                dossier["horizon_sortie_ans"] = st.number_input("Horizon de sortie (ans)", 1, 12, int(dossier.get("horizon_sortie_ans", 5)), 1, key=f"hs_{dossier['id']}")
            with c_i2:
                dossier["multiple_sortie_ebe"] = st.number_input("Multiple prudent EBE sortie (x)", 1.0, 15.0, float(dossier.get("multiple_sortie_ebe", 6.0)), 0.5, key=f"me_{dossier['id']}")
            with c_i3:
                dossier["rendement_annuel_pct"] = st.number_input("Dividende annuel estimé (%)", 0.0, 20.0, float(dossier.get("rendement_annuel_pct", 3.0)), 0.5, key=f"ra_{dossier['id']}")
            dossier["mecanisme_rendement_sortie"] = st.text_input(
                "Scénario de sortie & clauses de protection / rendement",
                value=str(dossier.get("mecanisme_rendement_sortie", "")),
                key=f"mr_{dossier['id']}",
            )
            calc_i = calculer_bp_et_retraitements(dossier)
            st.metric(f"Valeur de sortie estimée ({calc_i['horizon_sortie_ans']}a)", f"{calc_i['valo_sortie_ke']:.0f} k€", f"Part inv. : {calc_i['valeur_part_sortie_ke']:.0f} k€")
            st.metric("Multiple / TRI estimé investisseur", f"{calc_i['multiple_inv']:.2f}x", f"TRI : {calc_i['tri_estime_pct']:.1f} %/an")

    with t4:
        st.subheader(f"Crash-Test de Réalisme Sectoriel — {dossier['secteur']}")
        bilan_t4 = evaluer_bm_complet(dossier)
        st.dataframe(pd.DataFrame(bilan_t4["controles"]), use_container_width=True, hide_index=True)

        st.divider()
        st.subheader("Retraitements de l'auditeur (Stress-test & recalage aux normes du secteur)")
        r1, r2, r3 = st.columns(3)
        with r1:
            dossier["decote_ca_expert_pct"] = st.slider("Décote prudente sur le CA A3 (%)", 0.0, 40.0, float(dossier["decote_ca_expert_pct"]), 1.0, key=f"dca_{dossier['id']}")
            dossier["bfr_jours_expert"] = st.slider("BFR normatif retenu par l'expert (jours de CA)", -60.0, 120.0, float(dossier["bfr_jours_expert"]), 1.0, key=f"bfre_{dossier['id']}")
        with r2:
            dossier["recalage_achats_pts"] = st.slider("Recalage Achats (points de % CA)", -10.0, 15.0, float(dossier["recalage_achats_pts"]), 0.5, key=f"rach_{dossier['id']}")
            dossier["recalage_mo_pts"] = st.slider("Recalage Main-d'œuvre (points de % CA)", -10.0, 15.0, float(dossier["recalage_mo_pts"]), 0.5, key=f"rmo_{dossier['id']}")
        with r3:
            dossier["recalage_immo_pts"] = st.slider("Recalage Immobilier (points de % CA)", -5.0, 10.0, float(dossier["recalage_immo_pts"]), 0.5, key=f"rim_{dossier['id']}")
            dossier["recalage_fg_pts"] = st.slider("Recalage Frais généraux / Mkt (points de % CA)", -5.0, 10.0, float(dossier["recalage_fg_pts"]), 0.5, key=f"rfg_{dossier['id']}")

        col_m_rf, col_m_vig = st.columns(2)
        with col_m_rf:
            dossier["nb_red_flags_manuels"] = st.number_input("Red Flags additionnels relevés par l'auditeur", 0, 10, int(dossier["nb_red_flags_manuels"]), 1, key=f"rfm_{dossier['id']}")
        with col_m_vig:
            dossier["nb_vigilances_manuelles"] = st.number_input("Points de vigilance additionnels", 0, 10, int(dossier["nb_vigilances_manuelles"]), 1, key=f"vgm_{dossier['id']}")

        calc_after = calculer_bp_et_retraitements(dossier)
        st.markdown("#### Impact immédiat du retraitement expert (Horizon A3 & Sortie)")
        comp_df = pd.DataFrame([
            {"Indicateur": "Chiffre d'affaires A3 (k€)", "BP Porteur": calc_after["ca_a3"], "BP Retraité Expert": calc_after["ca_exp_a3"], "Écart": round(calc_after["ca_exp_a3"] - calc_after["ca_a3"], 1)},
            {"Indicateur": "EBE / EBITDA A3 (k€)", "BP Porteur": calc_after["ebe_bp_ke"], "BP Retraité Expert": calc_after["ebe_exp_ke"], "Écart": round(calc_after["ebe_exp_ke"] - calc_after["ebe_bp_ke"], 1)},
            {"Indicateur": "Marge d'EBE (%)", "BP Porteur": calc_after["ebe_bp_pct"], "BP Retraité Expert": calc_after["ebe_exp_pct"], "Écart": round(calc_after["ebe_exp_pct"] - calc_after["ebe_bp_pct"], 1)},
            {"Indicateur": "Résultat Net A3 (k€)", "BP Porteur": calc_after["rn_bp_ke"], "BP Retraité Expert": calc_after["rn_exp_ke"], "Écart": round(calc_after["rn_exp_ke"] - calc_after["rn_bp_ke"], 1)},
            {"Indicateur": "BFR à financer (k€)", "BP Porteur": calc_after["bfr_bp_ke"], "BP Retraité Expert": calc_after["bfr_exp_ke"], "Écart": round(calc_after["bfr_exp_ke"] - calc_after["bfr_bp_ke"], 1)},
            {"Indicateur": "Solde Plan de Financement (k€)", "BP Porteur": calc_after["ecart_financement_bp"], "BP Retraité Expert": calc_after["ecart_financement_exp"], "Écart": round(calc_after["ecart_financement_exp"] - calc_after["ecart_financement_bp"], 1)},
        ])
        st.dataframe(comp_df, use_container_width=True, hide_index=True)

    with t5:
        bilan = evaluer_bm_complet(dossier)
        c1, c2, c3 = st.columns(3)
        c1.metric("Note pondérée / 100", f"{bilan['score_pondere']:.1f} / 100", f"{bilan['ecart_seuil']:+.1f} vs 65")
        c2.metric("Avis expert (amont comité)", bilan["statut"])
        c3.metric("Red Flags totaux", str(bilan["nb_rf_total"]))

        st.info(f"**Pourquoi ce n'est pas une moyenne simple :** {bilan['explication_note']}")

        for cond in bilan["conditions_liste"]:
            st.markdown(f"- {'✅' if cond['validee'] else '❌'} **{cond['libelle']}** — {cond['detail']}")

        st.divider()
        col_r, col_f = st.columns([1.15, 1])
        with col_r:
            st.subheader("Toile d'araignée — BP Porteur vs Seuil 65% vs BP Pondéré")
            render_radar(bilan["radar"], dossier["nom_cible"])
        with col_f:
            st.subheader("Red Flags & Vigilances sectorielles")
            st.markdown("**Red Flags détectés**")
            if bilan["red_flags_auto"]:
                for rf in bilan["red_flags_auto"]:
                    st.markdown(f"- 🚩 {rf}")
            else:
                st.markdown("- ✅ Aucun Red Flag sectoriel automatique.")

            st.markdown("**Points de vigilance**")
            if bilan["vigilances_auto"]:
                for vg in bilan["vigilances_auto"]:
                    st.markdown(f"- ⚠️ {vg}")
            else:
                st.markdown("- ✅ Ratios dans les fourchettes attendues.")

        st.divider()
        st.subheader("Diagnostic de réalisme sectoriel & économique (modifiable ou réécrivable)")
        if not str(dossier.get("diagnostic_editable") or "").strip():
            dossier["diagnostic_editable"] = bilan["diag_defaut"]
        if st.button("Régénérer la base du diagnostic", key=f"reg_d_{dossier['id']}"):
            dossier["diagnostic_editable"] = bilan["diag_defaut"]
            st.rerun()
        dossier["diagnostic_editable"] = st.text_area(
            "Diagnostic opérationnel et sectoriel du Business Model",
            value=str(dossier["diagnostic_editable"]),
            height=175,
            key=f"txt_d_{dossier['id']}",
        )

        st.subheader("Recommandations et conséquences (modifiable ou réécrivable)")
        if not str(dossier.get("recommandations_editables") or "").strip():
            dossier["recommandations_editables"] = bilan["recos_defaut"]
        if st.button("Régénérer la base des recommandations", key=f"reg_r_{dossier['id']}"):
            dossier["recommandations_editables"] = bilan["recos_defaut"]
            st.rerun()
        dossier["recommandations_editables"] = st.text_area(
            "Recommandations et conséquences (à court terme et pour l'avis expert)",
            value=str(dossier["recommandations_editables"]),
            height=150,
            key=f"txt_r_{dossier['id']}",
        )

        st.subheader("Avis expert rédigé en amont du comité (modifiable ou réécrivable)")
        bilan_final = evaluer_bm_complet(dossier)
        if not str(dossier.get("avis_editable") or "").strip():
            dossier["avis_editable"] = bilan_final["avis_defaut"]
        if st.button("Régénérer la base de l'avis expert", key=f"reg_a_{dossier['id']}"):
            dossier["avis_editable"] = bilan_final["avis_defaut"]
            st.rerun()
        dossier["avis_editable"] = st.text_area(
            "Avis expert complet",
            value=str(dossier["avis_editable"]),
            height=270,
            key=f"txt_a_{dossier['id']}",
        )

        bilan_export = evaluer_bm_complet(dossier)
        b1, b2, b3, b4 = st.columns(4)
        with b1:
            st.download_button(
                "Télécharger l'avis (.md)",
                data=bilan_export["avis_retenu"].encode("utf-8"),
                file_name=f"archetype_bm_avis_{dossier['nom_cible'].lower().replace(' ', '_')}.md",
                mime="text/markdown",
            )
        with b2:
            st.download_button(
                "Exporter Excel (.xlsx)",
                data=build_excel_bm(dossier, bilan_export),
                file_name=f"archetype_bm_{dossier['nom_cible'].lower().replace(' ', '_')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        with b3:
            st.download_button(
                "Télécharger TBI-RU (.html)",
                data=build_tbi_ru_bm_html(dossier, bilan_export).encode("utf-8"),
                file_name=f"TBI_RU_BM_{dossier['nom_cible'].lower().replace(' ', '_')}.html",
                mime="text/html",
            )
        with b4:
            if st.button("Sauvegarder dans Supabase", key=f"sb_bm_{dossier['id']}"):
                sb = init_supabase_client()
                if save_bm_to_supabase(sb, dossier, bilan_export):
                    st.success("Dossier enregistré dans Supabase.")
                else:
                    st.warning("Supabase non configuré ou table business_models absente : conservé en session.")


def main() -> None:
    st.set_page_config(page_title=f"{NOM_SOLUTION} — Réalisme Sectoriel & BP", page_icon="📈", layout="wide")
    ensure_state()
    vue = render_sidebar()
    dossier = get_active_bm()
    if vue == "Audit & Construction du BM":
        render_audit_bm(dossier)
    else:
        render_portefeuille()


if __name__ == "__main__":
    main()
