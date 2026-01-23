class FactureCRUD:
    def get_facture_by_id(self, facture_id: str):
        # Ici tu brancheras MongoDB, pour l'instant mock
        return {
            "numero": "F-2024-001",
            "emetteur": {"nom": "Ma Société", "adresse": "1 rue de Paris"},
            "client": {"nom": "Client Test", "adresse": "10 avenue Lyon"},
            "lignes": [
                {"description": "Prestation A", "quantite": 2, "prix": 100},
                {"description": "Prestation B", "quantite": 1, "prix": 50},
            ],
            "total_ht": 250,
            "tva": 50,
            "total_ttc": 300
        }
