from app.crud.reglages_crud import ReglagesCRUD
from app.models.reglages_model import (
    ID_DOCUMENT_GLOBAL,
    ReglagesEffectifs,
    ReglagesGlobaux,
    ReglagesGlobauxUpdate,
    ReglagesOrganismeUpdate,
    id_document_organisme,
)
from app.services.base import ServiceBase
from fastapi import HTTPException, status

CHAMPS_SURCHARGEABLES = ("marge_bp", "plafond_organisme_centimes", "plafond_utilisateur_centimes")


class ReglagesService(ServiceBase):
    """Lecture et modification des réglages de consommation (taux, marge, plafonds)."""

    def __init__(self):
        super().__init__()
        self.crud = ReglagesCRUD()

    def obtenir_globaux(self) -> ReglagesGlobaux:
        """Réglages globaux : valeurs enregistrées, complétées par les valeurs par défaut du code."""
        document = self.crud.obtenir_globaux() or {}
        valeurs = {}
        for champ in ReglagesGlobaux.model_fields:
            if champ in document:
                valeurs[champ] = document[champ]
        return ReglagesGlobaux(**valeurs)

    def mettre_a_jour_globaux(self, modification: ReglagesGlobauxUpdate, par: str) -> ReglagesGlobaux:
        a_definir = modification.model_dump(exclude_none=True)
        if a_definir:
            self.crud.modifier(ID_DOCUMENT_GLOBAL, a_definir, [], par)
        return self.obtenir_globaux()

    def obtenir_surcharges(self, organism_id: str) -> dict:
        """Surcharges enregistrées pour l'organisme (seulement les champs définis)."""
        document = self.crud.obtenir_organisme(organism_id) or {}
        surcharges = {}
        for champ in CHAMPS_SURCHARGEABLES:
            if document.get(champ) is not None:
                surcharges[champ] = document[champ]
        return surcharges

    def mettre_a_jour_surcharges(self, organism_id: str, modification: ReglagesOrganismeUpdate, par: str) -> dict:
        if not self.crud.organisme_existe(organism_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organisme introuvable")
        envoyes = modification.model_dump(exclude_unset=True)
        a_definir = {}
        a_retirer = []
        for champ, valeur in envoyes.items():
            if valeur is None:
                a_retirer.append(champ)
            else:
                a_definir[champ] = valeur
        if a_definir or a_retirer:
            self.crud.modifier(id_document_organisme(organism_id), a_definir, a_retirer, par)
        return self.obtenir_surcharges(organism_id)

    def obtenir_effectifs(self, organism_id: str | None) -> ReglagesEffectifs:
        """Valeurs appliquées : surcharge de l'organisme sinon valeur globale. Sans organisme, valeurs globales."""
        valeurs = self.obtenir_globaux().model_dump()
        if organism_id:
            valeurs.update(self.obtenir_surcharges(organism_id))
        return ReglagesEffectifs(**valeurs)
