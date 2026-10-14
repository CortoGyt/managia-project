"""Modèles Pydantic pour les opérations d'import/export CSV."""

from typing import Literal

from pydantic import BaseModel, Field


class CSVRowData(BaseModel):
    """
    Une ligne d'un aperçu d'import CSV, telle que renvoyée à POST /confirm.

    Reflète exactement la forme produite par CsvService._group_rows() (l'étape
    d'aperçu). Tous les champs sont requis afin qu'une charge malformée ou fabriquée
    à la main — une clé manquante, un nom de colonne mal orthographié, un bug client
    qui saute complètement /process — soit rejetée avec un 422 clair à la frontière
    de l'API, plutôt que de retomber silencieusement sur "" via dict.get() plus loin
    dans csv_service.py et de créer des utilisateurs avec des noms vides.

    Volontairement PAS EmailStr sur Formateur_mail/Eleve_Mail : selon "type", l'un
    des deux est légitimement vide (le Eleve_Mail d'une ligne "formateur" est vide,
    sauf si cette même ligne CSV porte aussi un formé). Le format de l'email est déjà
    validé en amont via EMAIL_REGEX, remonté ici via formateur_email_error/email_error
    - ce modèle comble l'écart de "mauvaise forme", pas une revalidation de la syntaxe
    de l'email.
    """
    Groupe: str = Field(..., min_length=1)
    Formateur_NOM: str
    Formateur_Prénom: str
    Formateur_mail: str
    Eleve_NOM: str
    Eleve_Prenom: str
    Eleve_Mail: str
    formateur_email_error: bool
    email_error: bool
    type: Literal["formateur", "eleve"]


class CSVError(BaseModel):
    """Erreur structurée issue du traitement CSV, avec localisation et contexte."""
    field: str = Field(..., description="Le champ/colonne CSV à l'origine de l'erreur")
    error_message: str = Field(..., description="Description d'erreur lisible par un humain")
    row_context: str | None = Field(
        default=None,
        description="Contexte sur la ligne/le groupe en échec (ex. : 'Groupe: Group1, Eleve: student@example.com')"
    )


class CSVPreviewResponse(BaseModel):
    """Réponse de l'endpoint d'aperçu CSV."""
    success: bool = Field(..., description="Indique si l'aperçu a réussi")
    count: int = Field(default=0, description="Nombre de lignes analysées")
    invalid_emails: int = Field(default=0, description="Nombre de lignes avec des emails invalides")
    preview: list[dict] = Field(default_factory=list, description="Données d'aperçu groupées")
    errors: list[CSVError] = Field(
        default_factory=list,
        description="Erreurs de validation rencontrées pendant l'analyse"
    )


class CSVActivationLink(BaseModel):
    """Lien d'activation d'un formé créé par l'import, à transmettre quand l'envoi de mail est désactivé."""
    email: str = Field(..., description="Email du formé qui doit utiliser le lien")
    nom: str = Field(default="", description="Nom du formé")
    prenom: str = Field(default="", description="Prénom du formé")
    activation_path: str = Field(..., description="Chemin relatif d'activation, ex. /sign-up?session_token=...")


class CSVImportResponse(BaseModel):
    """Réponse de l'endpoint de confirmation d'import CSV."""
    success: bool = Field(..., description="Indique si l'import a réussi")
    users: int = Field(default=0, description="Nombre d'utilisateurs créés")
    groups: int = Field(default=0, description="Nombre de groupes créés/mis à jour")
    emails_sent: int = Field(default=0, description="Nombre d'emails d'invitation réellement envoyés (0 si MAIL_ENABLED est désactivé)")
    activation_links: list[CSVActivationLink] = Field(
        default_factory=list,
        description="Liens d'activation des formés créés, renvoyés uniquement quand l'envoi de mail est désactivé"
    )
    errors: list[CSVError] = Field(
        default_factory=list,
        description="Liste des erreurs rencontrées pendant l'import, par ligne avec l'information du champ"
    )


class AffectedGroup(BaseModel):
    """Groupe affecté par un formateur manquant."""
    groupe_name: str = Field(..., description="Nom du groupe")
    eleve_count: int = Field(..., description="Nombre de formés dans ce groupe")


class FormateursValidationError(BaseModel):
    """Rapport de validation par formateur : formateur manquant avec les groupes affectés."""
    formateur_email: str = Field(..., description="Email du formateur manquant")
    affected_groups: list[AffectedGroup] = Field(
        ...,
        description="Groupes affectés par ce formateur manquant"
    )
    total_eleves: int = Field(..., description="Total des formés affectés sur tous les groupes")
    reason: str | None = Field(
        default=None,
        description="Motif de l'échec de validation : 'not_found' ou 'wrong_organization'"
    )


class FormateursValidationReport(BaseModel):
    """Rapport de validation des formateurs pendant l'aperçu CSV."""
    missing_formateurs: list[FormateursValidationError] = Field(
        ...,
        description="Liste des formateurs manquants et de leur impact"
    )
    total_missing_formateurs: int = Field(..., description="Nombre de formateurs manquants")
    total_affected_eleves: int = Field(..., description="Total des formés affectés par les formateurs manquants")
    total_affected_groups: int = Field(..., description="Total des groupes affectés")


class CSVPreviewResponseWithValidation(BaseModel):
    """Réponse d'aperçu étendue pouvant inclure le rapport de validation des formateurs."""
    success: bool = Field(..., description="Indique si l'aperçu a réussi (formateurs validés)")
    count: int = Field(default=0, description="Nombre de lignes analysées")
    invalid_emails: int = Field(default=0, description="Nombre de lignes avec des emails invalides")
    preview: list[dict] = Field(default_factory=list, description="Données d'aperçu groupées (vide si la validation a échoué)")
    errors: list[CSVError] = Field(
        default_factory=list,
        description="Erreurs de validation rencontrées pendant l'analyse"
    )
    formateurs_validation: FormateursValidationReport | None = Field(
        default=None,
        description="Rapport de validation des formateurs (présent si des formateurs sont manquants)"
    )
