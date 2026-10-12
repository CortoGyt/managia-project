"""Règles d'émission d'une facture : vérifications préalables et snapshots figés.

Fonctions pures, sans accès à la base : le service les appelle à l'intérieur de la
transaction d'émission.
"""

from datetime import date

from app.models.facture_model import INDEMNITE_RECOUVREMENT_DEFAUT_CENTS
from app.utils.facture.facture_calculs import formater_euros

# Indemnité forfaitaire de recouvrement : minimum légal (40 EUR)
INDEMNITE_MINIMALE_CENTS = INDEMNITE_RECOUVREMENT_DEFAUT_CENTS

PAYS_PAR_DEFAUT = "FR"

# (nom du champ dans l'organisme, libellé affiché à l'utilisateur)
CHAMPS_OBLIGATOIRES_EMETTEUR = (
    ("nom", "nom"),
    ("adresse", "adresse"),
    ("code_postal", "code postal"),
    ("ville", "ville"),
    ("contact", "contact"),
    ("siren", "SIREN"),
    ("siret", "SIRET"),
    ("forme_juridique", "forme juridique"),
)
CHAMPS_OBLIGATOIRES_CLIENT = (
    ("nom", "nom"),
    ("adresse", "adresse"),
    ("code_postal", "code postal"),
    ("ville", "ville"),
    ("contact", "contact"),
)

# Liste blanche des champs copiés dans le snapshot : jamais admin_ids, _id, created_at, etc.
CHAMPS_SNAPSHOT_COMMUNS = (
    "nom",
    "adresse",
    "code_postal",
    "ville",
    "contact",
    "org_code",
    "siren",
    "siret",
    "tva_intracom",
    "forme_juridique",
    "capital_social_cents",
    "ville_rcs",
    "pays",
)
# Coordonnées bancaires : uniquement pour l'émetteur (elles figurent sur sa facture)
CHAMPS_SNAPSHOT_EMETTEUR_SEULEMENT = (
    "iban",
    "bic",
    "numero_declaration_activite",
)


def _est_vide(valeur) -> bool:
    if valeur is None:
        return True
    if isinstance(valeur, str) and valeur.strip() == "":
        return True
    return False


def _lire_date(texte) -> date | None:
    """Lit une date ISO AAAA-MM-JJ, ou renvoie None si elle est absente ou invalide."""
    if not isinstance(texte, str):
        return None
    try:
        return date.fromisoformat(texte)
    except ValueError:
        return None


def _verifier_organisme(organisme: dict, champs: tuple, prefixe: str) -> list:
    problemes = []
    for nom, libelle in champs:
        if _est_vide(organisme.get(nom)):
            problemes.append(f"{prefixe} : {libelle} manquant")
    return problemes


def _verifier_tva(facture: dict, emetteur: dict) -> list:
    """Numéro de TVA intracom si au moins une ligne est taxée ; mention d'exonération
    si au moins une ligne est à 0 %."""
    problemes = []
    a_une_ligne_taxee = False
    a_une_ligne_exoneree = False
    for ligne in facture.get("lignes") or []:
        if ligne.get("taux_tva_bp", 0) > 0:
            a_une_ligne_taxee = True
        else:
            a_une_ligne_exoneree = True

    if a_une_ligne_taxee and _est_vide(emetteur.get("tva_intracom")):
        problemes.append(
            "numéro de TVA intracommunautaire de l'émetteur manquant "
            "(requis car la facture comporte de la TVA)"
        )
    if a_une_ligne_exoneree and _est_vide(facture.get("mention_tva")):
        problemes.append(
            "mention d'exonération de TVA manquante "
            "(requise car la facture comporte des lignes à 0 %)"
        )
    return problemes


def _verifier_facture(facture: dict, emetteur: dict, date_emission: date, type_document: str) -> list:
    """Vérifications propres au document. Un avoir n'a pas de date de prestation, de date
    d'échéance, de conditions de paiement, de pénalités de retard ni d'indemnité de
    recouvrement à vérifier : ce n'est pas une dette assortie d'un délai de paiement,
    seules les lignes, le total et les mentions de TVA comptent.
    """
    problemes = []
    est_facture = type_document == "facture"

    if not facture.get("lignes"):
        problemes.append("le document ne comporte aucune ligne")
    if facture.get("total_ht_cents", 0) <= 0:
        problemes.append("le total HT doit être supérieur à 0")

    if est_facture:
        if _est_vide(facture.get("date_prestation")):
            problemes.append("date de prestation manquante")
        elif _lire_date(facture.get("date_prestation")) is None:
            problemes.append("date de prestation invalide")

        if _est_vide(facture.get("date_echeance")):
            problemes.append("date d'échéance manquante")
        else:
            echeance = _lire_date(facture.get("date_echeance"))
            if echeance is None:
                problemes.append("date d'échéance invalide")
            elif echeance < date_emission:
                problemes.append(
                    "la date d'échéance ne peut pas précéder la date d'émission "
                    f"({date_emission.strftime('%d/%m/%Y')})"
                )

        if _est_vide(facture.get("conditions_paiement")):
            problemes.append("conditions de paiement manquantes")
        if facture.get("taux_penalites_retard_bp") is None:
            problemes.append("taux des pénalités de retard manquant")

        indemnite = facture.get("indemnite_recouvrement_cents")
        if indemnite is None or indemnite < INDEMNITE_MINIMALE_CENTS:
            problemes.append(
                "indemnité forfaitaire de recouvrement inférieure au minimum légal de "
                f"{formater_euros(INDEMNITE_MINIMALE_CENTS)}"
            )

    problemes.extend(_verifier_tva(facture, emetteur))
    return problemes


def verifier_pret_pour_emission(
    facture: dict, emetteur: dict, client: dict, date_emission: date, type_document: str
) -> dict:
    """Liste tout ce qui empêche d'émettre le document. Deux listes, vides si tout est en ordre :

    - "organismes" : champs manquants chez l'émetteur ou le client (seul un SuperAdmin
      peut compléter un organisme) ;
    - "facture" : champs manquants ou incohérents sur le document lui-même, selon son type
      (facture ou avoir).
    """
    problemes_organismes = _verifier_organisme(emetteur, CHAMPS_OBLIGATOIRES_EMETTEUR, "Organisme émetteur")
    problemes_organismes.extend(_verifier_organisme(client, CHAMPS_OBLIGATOIRES_CLIENT, "Client"))

    pays_client = client.get("pays") or PAYS_PAR_DEFAUT
    if pays_client == PAYS_PAR_DEFAUT and _est_vide(client.get("siren")):
        problemes_organismes.append("Client : SIREN manquant")

    return {
        "organismes": problemes_organismes,
        "facture": _verifier_facture(facture, emetteur, date_emission, type_document),
    }


def construire_snapshot(organisme: dict, est_emetteur: bool) -> dict:
    """Copie figée d'un organisme au moment de l'émission, par liste blanche de champs.

    Le snapshot du client ne contient jamais de coordonnées bancaires. Le pays vaut FR
    quand l'organisme n'en a pas (valeur par défaut des organismes).
    """
    snapshot = {"organism_id": str(organisme["_id"])}

    champs = list(CHAMPS_SNAPSHOT_COMMUNS)
    if est_emetteur:
        champs.extend(CHAMPS_SNAPSHOT_EMETTEUR_SEULEMENT)

    for champ in champs:
        valeur = organisme.get(champ)
        if valeur is not None:
            snapshot[champ] = valeur

    if "pays" not in snapshot:
        snapshot["pays"] = PAYS_PAR_DEFAUT
    return snapshot
