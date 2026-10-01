import gridfs
from app.crud.base_crud import BaseCRUD
from bson import ObjectId
from gridfs.errors import NoFile

NOM_COLLECTION_PDF = "factures_pdf"


class FacturePdfCRUD(BaseCRUD):
    """Archivage des PDF de factures dans GridFS (collections factures_pdf.files et .chunks).

    Un fichier archivé n'est jamais modifié : on le crée, on le lit, et on ne le supprime que
    pour retirer le doublon d'une génération concurrente qui a perdu la course.
    """

    def __init__(self):
        super().__init__()
        self.fs = gridfs.GridFS(self.mongo_access.db, collection=NOM_COLLECTION_PDF)

    def store(self, octets: bytes, nom_fichier: str, metadonnees: dict) -> ObjectId:
        """Enregistre un PDF et renvoie l'identifiant du fichier GridFS."""
        return self.fs.put(
            octets,
            filename=nom_fichier,
            content_type="application/pdf",
            metadata=metadonnees,
        )

    def read(self, file_id: ObjectId) -> bytes | None:
        """Renvoie le contenu du fichier, ou None s'il n'existe pas."""
        try:
            return self.fs.get(file_id).read()
        except NoFile:
            return None

    def delete(self, file_id: ObjectId) -> None:
        self.fs.delete(file_id)
