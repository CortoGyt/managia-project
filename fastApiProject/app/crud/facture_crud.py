from datetime import datetime, timezone

from app.crud.base_crud import BaseCRUD
from app.crud.organismes_crud import OrganismeCRUD


class FactureCRUD(BaseCRUD):

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.facture_collection
        self.organisme_crud = OrganismeCRUD()

    def generate_facture_numero(self) -> str:
        """Génère un numéro unique : F-2026-001"""
        year = datetime.now(timezone.utc).year
        last_facture = self.db.find_one(
            {"numero": {"$regex": f"^F-{year}-"}},
            sort=[("created_at", -1)]
        )
        if not last_facture:
            seq = 1
        else:
            seq = int(last_facture["numero"].split("-")[-1]) + 1
        return f"F-{year}-{seq:03d}"

    def create_facture(self, emetteur_id: str, client_slug: str, lignes: list) -> dict:
        """
        Crée une facture et l'enregistre dans MongoDB.
        """
        from datetime import datetime

        from app.crud.organismes_crud import OrganismeCRUD

        organisme_crud = OrganismeCRUD()

        # Récupère l'ID réel du client à partir du slug
        client = organisme_crud.get_organisme_by_slug(client_slug)
        if not client:
            raise ValueError(f"Client '{client_slug}' introuvable")

        numero = self.generate_facture_numero()
        total_ht = 0
        for l in lignes:
            total_ht += l.get("quantite", 0) * l.get("prix", 0)
        tva = total_ht * 0.2  # TVA 20%
        total_ttc = total_ht + tva

        facture_doc = {
            "numero": numero,
            "emetteur_id": emetteur_id,
            "client_id": str(client["_id"]),
            "lignes": lignes,
            "total_ht": total_ht,
            "tva": tva,
            "total_ttc": total_ttc,
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        result = self.db.insert_one(facture_doc)
        facture_doc["_id"] = result.inserted_id

        # Injecte les organismes complets
        facture_doc["emetteur"] = organisme_crud.get_organisme_for_facture(emetteur_id)
        facture_doc["client"] = client

        return facture_doc
