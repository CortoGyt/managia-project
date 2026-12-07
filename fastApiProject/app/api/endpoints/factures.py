from app.api.dependencies import exiger_roles
from app.core.audit import AuditAction, champs_modifies, lire_etat_avant, tracer_audit
from app.core.logger import get_logger
from app.models.facturation_consommation_model import GenererBrouillonsConsommation
from app.models.facture_model import (
    OBJECT_ID_PATTERN,
    FactureCreate,
    FactureDisplay,
    FactureUpdate,
    StatutFacture,
)
from app.services.facturation_consommation_service import FacturationConsommationService
from app.services.facture_service import FactureService
from fastapi import APIRouter, Query, Response, Security, status

# Rôles autorisés à lire : l'Admin est destinataire (documents émis adressés à son organisme)
ROLES_LECTURE_FACTURATION = ("SuperAdmin", "Admin")
# Rôles autorisés à créer, modifier, émettre et supprimer : seule la plateforme émet
ROLES_ECRITURE_FACTURATION = ("SuperAdmin",)

router = APIRouter()
facture_service = FactureService()
facturation_consommation_service = FacturationConsommationService()
logger = get_logger(__name__)


def _tracer(action, current_user, cible=None, org_id=None, details=None, erreur=None):
    """
    Écrit une ligne d'audit : SUCCESS en niveau INFO, FAILURE en niveau WARNING.

    Les routes l'appellent aussi sur échec (capture large volontaire, suivie d'un `raise` nu) pour
    que la tentative laisse une trace ; le type et le détail de l'exception restent inchangés.
    Aucun montant ni contenu de ligne n'est journalisé : identifiants, numéro, statut et organisme seulement.
    """
    tracer_audit(logger, action, current_user.email, cible, org_id, details, erreur)


def _id_de(facture: dict) -> str:
    """Identifiant d'un document renvoyé par le service (clé _id ou id)."""
    return str(facture.get("_id") or facture.get("id") or "")


@router.post("/", response_model=FactureDisplay, status_code=201)
def creer_facture_brouillon(
    facture_data: FactureCreate,
    current_user=Security(exiger_roles(*ROLES_ECRITURE_FACTURATION))
):
    """
    Crée un brouillon de facture (sans numéro : le numéro est attribué à l'émission).

    CHAMPS REQUIS dans FactureCreate :
    - client_id : str - ID de l'organisme client (différent de l'émetteur)
    - lignes : liste de 1 à 50 lignes (description, quantite_centiemes, prix_unitaire_ht_cents, taux_tva_bp)

    UNITÉS : montants en centimes, quantités en centièmes (100 = 1), taux en points de base (2000 = 20 %).
    Les totaux sont calculés par le serveur et ne peuvent pas être envoyés.

    ÉMETTEUR : emetteur_id est obligatoire (organisme au nom duquel la facture est émise).
    L'écriture est réservée au SuperAdmin : l'Admin est destinataire des factures.
    """
    try:
        facture = facture_service.creer_brouillon(facture_data, current_user)
    except Exception as e:
        _tracer(AuditAction.FACTURE_CREATE, current_user, None, facture_data.client_id, erreur=e)
        raise
    _tracer(
        AuditAction.FACTURE_CREATE,
        current_user,
        _id_de(facture),
        facture.get("client_id"),
        {"type": facture.get("type"), "statut": facture.get("statut"), "emetteur_id": facture.get("emetteur_id")},
    )
    return facture


@router.post("/consommation/generer", status_code=200)
def generer_brouillons_consommation(
    demande: GenererBrouillonsConsommation,
    current_user=Security(exiger_roles("SuperAdmin"))
):
    """
    Génère les brouillons de facture de la consommation d'un mois terminé (SuperAdmin uniquement).

    Un brouillon par organisme consommateur, émis au nom de l'organisme défini par
    PUT /reglages/facturation. Une ligne par modèle, TVA à 20 %, prix figé au taux et à la marge
    de l'organisme au moment de la génération. Rien n'est émis : chaque brouillon se vérifie, se
    complète (date d'échéance, par exemple) puis s'émet à la main.

    Relançable sans risque : un organisme déjà facturé pour la période est listé dans "deja_factures".
    Le compte rendu liste aussi les organismes ignorés et les réservations vidéo encore ouvertes
    (non facturées, elles le seront le mois de leur règlement).

    ERREURS : 400 (mois non terminé, ou organisme émetteur non défini).
    """
    try:
        compte_rendu = facturation_consommation_service.generer_brouillons(demande.periode, current_user)
    except Exception as e:
        _tracer(AuditAction.FACTURE_GENERATE, current_user, demande.periode, erreur=e)
        raise
    crees = compte_rendu.get("crees", [])
    details = {
        "crees": len(crees),
        "deja_factures": len(compte_rendu.get("deja_factures", [])),
        "ignores": len(compte_rendu.get("ignores", [])),
    }
    identifiants = []
    for cree in crees:
        if cree.get("facture_id"):
            identifiants.append(str(cree["facture_id"]))
    if identifiants:
        details["factures_creees"] = ",".join(identifiants)
    _tracer(AuditAction.FACTURE_GENERATE, current_user, demande.periode, details=details)
    return compte_rendu


@router.post("/{facture_id}/avoir", response_model=FactureDisplay, status_code=201)
def creer_avoir(
    facture_id: str,
    current_user=Security(exiger_roles(*ROLES_ECRITURE_FACTURATION))
):
    """
    Crée un brouillon d'avoir à partir d'une facture émise ou payée.

    Les lignes sont copiées de la facture d'origine (avoir total par défaut). C'est ensuite
    un brouillon comme un autre : PATCH /factures/{avoir_id} permet de retirer ou modifier
    des lignes avant émission pour obtenir un avoir partiel, puis
    POST /factures/{avoir_id}/emettre l'émet avec son propre numéro (A-AAAA-001).

    ERREURS : 404 (facture d'origine introuvable), 409 (la facture d'origine
    n'est pas une facture émise ou payée).
    """
    try:
        avoir = facture_service.creer_avoir(facture_id, current_user)
    except Exception as e:
        _tracer(AuditAction.FACTURE_CREDIT_NOTE, current_user, facture_id, erreur=e)
        raise
    _tracer(
        AuditAction.FACTURE_CREDIT_NOTE,
        current_user,
        _id_de(avoir),
        avoir.get("client_id"),
        {"facture_origine_id": facture_id},
    )
    return avoir


@router.post("/{facture_id}/emettre", response_model=FactureDisplay)
def emettre_facture(
    facture_id: str,
    current_user=Security(exiger_roles(*ROLES_ECRITURE_FACTURATION))
):
    """
    Émet un brouillon : attribue le numéro (F-AAAA-001), fige les informations de l'émetteur
    et du client, et passe la facture à l'état émise. Une facture émise n'est plus modifiable.

    VÉRIFICATIONS : si des informations manquent (organisme émetteur ou client, dates, conditions
    de paiement, mentions de TVA...), l'erreur 400 les liste toutes en une fois.
    Le brouillon reste inchangé et aucun numéro n'est consommé.

    ERREURS : 404 (facture introuvable), 409 (la facture n'est plus un brouillon),
    503 (base de données sans transactions).
    """
    try:
        facture = facture_service.emettre(facture_id, current_user)
    except Exception as e:
        _tracer(AuditAction.FACTURE_ISSUE, current_user, facture_id, erreur=e)
        raise
    _tracer(
        AuditAction.FACTURE_ISSUE,
        current_user,
        facture_id,
        facture.get("client_id"),
        {"type": facture.get("type"), "numero": facture.get("numero"), "statut": facture.get("statut")},
    )
    return facture


@router.post("/{facture_id}/marquer-payee", response_model=FactureDisplay)
def marquer_facture_payee(
    facture_id: str,
    current_user=Security(exiger_roles(*ROLES_ECRITURE_FACTURATION))
):
    """
    Marque une facture émise comme payée, avec la date du marquage.

    Définitif : il n'y a pas de transition retour. Une erreur de marquage se corrige
    manuellement en base, pas via l'API.

    ERREURS : 404 (facture introuvable), 409 (ce n'est pas une facture émise :
    un avoir, un brouillon, une facture déjà payée ou annulée).
    """
    try:
        facture = facture_service.marquer_payee(facture_id, current_user)
    except Exception as e:
        _tracer(AuditAction.FACTURE_MARK_PAID, current_user, facture_id, erreur=e)
        raise
    _tracer(
        AuditAction.FACTURE_MARK_PAID,
        current_user,
        facture_id,
        facture.get("client_id"),
        {"numero": facture.get("numero"), "statut": facture.get("statut")},
    )
    return facture


@router.get("/", response_model=list[FactureDisplay])
def lister_factures(
    statut: StatutFacture | None = None,
    emetteur_id: str | None = Query(default=None, pattern=OBJECT_ID_PATTERN),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    current_user=Security(exiger_roles(*ROLES_LECTURE_FACTURATION))
):
    """
    Liste les documents du périmètre de l'utilisateur, les plus récents d'abord.
    Un Admin ne reçoit que les documents émis dont son organisme est le client (jamais de brouillon).

    Paramètres de requête :
    - statut : filtre par statut (optionnel)
    - emetteur_id : filtre par organisme émetteur (SuperAdmin uniquement, ignoré pour un Admin)
    - skip, limit : pagination (limit entre 1 et 200, 50 par défaut)
    """
    return facture_service.lister_factures(
        current_user, statut=statut, emetteur_id=emetteur_id, skip=skip, limit=limit
    )


@router.get("/{facture_id}", response_model=FactureDisplay)
def obtenir_facture(
    facture_id: str,
    current_user=Security(exiger_roles(*ROLES_LECTURE_FACTURATION))
):
    """
    Récupère une facture par son ID.

    Un Admin ne voit que les documents émis adressés à son organisme (404 sinon).
    """
    return facture_service.obtenir_facture(facture_id, current_user)


@router.get("/{facture_id}/pdf")
def telecharger_facture_pdf(
    facture_id: str,
    current_user=Security(exiger_roles(*ROLES_LECTURE_FACTURATION))
):
    """
    Télécharge le PDF d'une facture.

    - Facture émise : le PDF archivé (généré une seule fois, toujours identique).
    - Brouillon : un PDF filigrané « BROUILLON », sans numéro, généré à la demande.

    ERREURS : 404 (introuvable, ou brouillon pour un Admin), 503 (génération de PDF indisponible sur ce serveur).
    """
    octets, nom_fichier = facture_service.obtenir_pdf(facture_id, current_user)
    return Response(
        content=octets,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{nom_fichier}"',
            "Cache-Control": "private, no-store",
        },
    )


@router.patch("/{facture_id}", response_model=FactureDisplay)
def mettre_a_jour_facture_brouillon(
    facture_id: str,
    facture_update_data: FactureUpdate,
    current_user=Security(exiger_roles(*ROLES_ECRITURE_FACTURATION))
):
    """
    Modifie un brouillon (409 si la facture n'est plus un brouillon).

    Si lignes est fourni, il remplace toutes les lignes et les totaux sont recalculés.
    Le statut, le numéro et les totaux ne sont pas modifiables.
    """
    envoyes = facture_update_data.model_dump(exclude_unset=True)
    avant = lire_etat_avant(lambda: facture_service.obtenir_facture(facture_id, current_user))
    try:
        facture = facture_service.mettre_a_jour_brouillon(facture_id, facture_update_data, current_user)
    except Exception as e:
        # En échec, rien n'a changé : la trace garde les champs que l'on tentait de modifier
        _tracer(AuditAction.FACTURE_UPDATE, current_user, facture_id, details={"fields_changed": ",".join(envoyes)}, erreur=e)
        raise
    _tracer(
        AuditAction.FACTURE_UPDATE,
        current_user,
        facture_id,
        facture.get("client_id"),
        {"fields_changed": champs_modifies(envoyes, avant, facture)},
    )
    return facture


@router.delete("/{facture_id}", status_code=204)
def supprimer_facture_brouillon(
    facture_id: str,
    current_user=Security(exiger_roles(*ROLES_ECRITURE_FACTURATION))
):
    """Supprime un brouillon (409 si la facture n'est plus un brouillon)."""
    try:
        facture_service.supprimer_brouillon(facture_id, current_user)
    except Exception as e:
        _tracer(AuditAction.FACTURE_DELETE, current_user, facture_id, erreur=e)
        raise
    _tracer(AuditAction.FACTURE_DELETE, current_user, facture_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
