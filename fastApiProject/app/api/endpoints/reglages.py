from app.api.dependencies import exiger_acces_organisme, exiger_roles
from app.core.audit import AuditAction, tracer_audit
from app.core.logger import get_logger
from app.models.facturation_consommation_model import ReglageFacturationUpdate
from app.models.reglages_model import ReglagesGlobauxUpdate, ReglagesOrganismeUpdate
from app.models.users_model import UserDisplay
from app.services.budget_service import BudgetService
from app.services.facturation_consommation_service import FacturationConsommationService
from app.services.organisme_service import OrganismeService
from app.services.reglages_service import ReglagesService
from fastapi import APIRouter, Depends, HTTPException, status

router = APIRouter()
logger = get_logger(__name__)
service = ReglagesService()
budget = BudgetService()
organismes = OrganismeService()
facturation = FacturationConsommationService()


def _tracer(action, utilisateur, cible=None, org_id=None, details=None, erreur=None):
    """
    Écrit une ligne d'audit : SUCCESS en niveau INFO, FAILURE en niveau WARNING.

    Les routes l'appellent aussi sur échec (capture large volontaire, suivie d'un `raise` nu) pour
    que la tentative laisse une trace ; le type et le détail de l'exception restent inchangés.
    """
    tracer_audit(logger, action, utilisateur.email, cible, org_id, details, erreur)


@router.get("")
async def lire_reglages_globaux(utilisateur: UserDisplay = Depends(exiger_roles("SuperAdmin"))):
    """Réglages globaux de consommation (taux USD vers EUR, marge, plafonds par défaut)."""
    return service.obtenir_globaux()


@router.put("")
async def modifier_reglages_globaux(
    modification: ReglagesGlobauxUpdate,
    utilisateur: UserDisplay = Depends(exiger_roles("SuperAdmin")),
):
    """Modifie les réglages globaux. Seuls les champs envoyés changent."""
    valeurs = modification.model_dump(exclude_none=True)
    try:
        resultat = service.mettre_a_jour_globaux(modification, utilisateur.email)
    except Exception as e:
        _tracer(AuditAction.SETTINGS_UPDATE, utilisateur, "globaux", details=valeurs, erreur=e)
        raise
    _tracer(AuditAction.SETTINGS_UPDATE, utilisateur, "globaux", details=valeurs)
    return resultat


@router.get("/facturation")
async def lire_reglage_facturation(utilisateur: UserDisplay = Depends(exiger_roles("SuperAdmin"))):
    """Organisme qui émet les factures de consommation (emetteur_id nul tant qu'il n'est pas défini)."""
    return facturation.obtenir_emetteur()


@router.put("/facturation")
async def modifier_reglage_facturation(
    modification: ReglageFacturationUpdate,
    utilisateur: UserDisplay = Depends(exiger_roles("SuperAdmin")),
):
    """Définit l'organisme émetteur des factures de consommation (l'organisme « plateforme »)."""
    try:
        resultat = facturation.definir_emetteur(modification.emetteur_id, utilisateur.email)
    except Exception as e:
        _tracer(AuditAction.SETTINGS_BILLING_UPDATE, utilisateur, "emetteur_id", modification.emetteur_id, erreur=e)
        raise
    _tracer(AuditAction.SETTINGS_BILLING_UPDATE, utilisateur, "emetteur_id", modification.emetteur_id)
    return resultat


@router.get("/organismes/{org_id}")
async def lire_reglages_organisme(
    org_id: str,
    utilisateur: UserDisplay = Depends(exiger_roles("SuperAdmin", "Admin")),
):
    """Surcharges de l'organisme et valeurs réellement appliquées. Un Admin ne lit que son organisme."""
    exiger_acces_organisme(org_id, utilisateur)
    return {
        "surcharges": service.obtenir_surcharges(org_id),
        "effectifs": service.obtenir_effectifs(org_id),
    }


@router.put("/organismes/{org_id}")
async def modifier_reglages_organisme(
    org_id: str,
    modification: ReglagesOrganismeUpdate,
    utilisateur: UserDisplay = Depends(exiger_roles("SuperAdmin")),
):
    """Modifie les surcharges d'un organisme (champ à null = retour à la valeur globale)."""
    valeurs = modification.model_dump(exclude_unset=True)
    try:
        service.mettre_a_jour_surcharges(org_id, modification, utilisateur.email)
    except Exception as e:
        _tracer(AuditAction.SETTINGS_ORG_UPDATE, utilisateur, org_id, org_id, valeurs, erreur=e)
        raise
    _tracer(AuditAction.SETTINGS_ORG_UPDATE, utilisateur, org_id, org_id, valeurs)
    return {
        "surcharges": service.obtenir_surcharges(org_id),
        "effectifs": service.obtenir_effectifs(org_id),
    }


@router.get("/consommation")
async def apercu_consommation_organismes(utilisateur: UserDisplay = Depends(exiger_roles("SuperAdmin"))):
    """Situation du mois de chaque organisme : consommation, plafond, réglages appliqués et surcharges."""
    apercu = []
    for organisme in organismes.lister_organismes():
        org_id = str(organisme["_id"])
        apercu.append(
            {
                "organism_id": org_id,
                "nom": organisme.get("nom", ""),
                "surcharges": service.obtenir_surcharges(org_id),
                **budget.situation_organisme(org_id),
            }
        )
    return apercu


@router.get("/organismes/{org_id}/consommation")
async def lire_consommation_organisme(
    org_id: str,
    utilisateur: UserDisplay = Depends(exiger_roles("SuperAdmin", "Admin")),
):
    """Situation du mois d'un organisme. Un Admin ne lit que son organisme."""
    exiger_acces_organisme(org_id, utilisateur)
    if not service.crud.organisme_existe(org_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organisme introuvable")
    return {"surcharges": service.obtenir_surcharges(org_id), **budget.situation_organisme(org_id)}
