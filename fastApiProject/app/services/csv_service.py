import csv
import io
import os
from datetime import datetime, timezone

import pandas as pd
from app.core.constants import (
    CSV_REQUIRED_COLUMNS,
    EMAIL_REGEX,
    MAX_FILE_SIZE_BYTES,
    MAX_FILE_SIZE_MB,
)
from app.core.error_handler import journaliser_operation_fichier
from app.core.exceptions import (
    DatabaseException,
    DuplicateResourceException,
    InvalidFileException,
    ValidationException,
)
from app.core.logger import get_logger
from app.core.validators import valider_email
from app.crud.users_crud import UserCRUD
from app.models.csv_models import (
    AffectedGroup,
    CSVActivationLink,
    CSVError,
    CSVImportResponse,
    CSVRowData,
    FormateursValidationError,
    FormateursValidationReport,
)
from app.models.users_model import UserCreate
from app.services.base import ServiceBase
from app.services.mail_service import construire_chemin_activation, est_mail_active
from app.services.user_service import UserService
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


class CsvService(ServiceBase):
    """Service d'import CSV (transaction MongoDB quand le replica set le permet, voir confirmer_import).

REFACTORISÉ : étend désormais ServiceBase pour l'accès MongoDB et utilise UserCRUD
pour une création d'utilisateur cohérente, avec validation, hachage et déduplication.

La gestion des exceptions par ligne est volontairement large (capture toutes les erreurs)
pour qu'une ligne CSV en erreur n'interrompe pas tout le lot d'import. La journalisation
des erreurs est précise afin de diagnostiquer les échecs.
    """
    def __init__(self):
        super().__init__()
        self.user_crud = UserCRUD()
        # Envoi du mail de mot de passe aux utilisateurs importés (le même que pour un utilisateur créé à la main)
        self.user_service = UserService()


    def traiter_apercu(self, filename: str, content: bytes, current_user=None) -> dict:
        """
        Valide, analyse et renvoie un aperçu groupé du CSV.

        Vérifie que tous les formateurs existent en base avant de renvoyer l'aperçu.
        Si des formateurs sont manquants, renvoie le rapport de validation à la place de l'aperçu.
        Cela évite d'ignorer silencieusement des formés lorsqu'un formateur est introuvable.
        """
        self._verifier_format_fichier(filename)
        self._verifier_taille_fichier(filename, content)
        df = self._analyser_csv(filename, content)
        self._verifier_colonnes(filename, df)
        df = self._nettoyer_dataframe(df)
        self._verifier_un_formateur_par_groupe(filename, df)
        grouped_data = self._grouper_lignes(df)
        invalid_count = int((df['formateur_email_error'] | df['email_error']).sum())

        logger.info(f"CSV traité avec succès : {len(grouped_data)} ligne(s), {invalid_count} email(s) invalide(s)")

        # Vérifie que tous les formateurs existent en base
        validation_result = self._verifier_formateurs(grouped_data, current_user)

        if not validation_result["success"]:
            logger.warning(
                f"Échec de la validation des formateurs du CSV : {validation_result['missing_count']} formateur(s) refusé(s), "
                f"{validation_result['affected_eleves']} formé(s) concerné(s)"
            )
            # Renvoie le rapport de validation à la place de l'aperçu
            return {
                "success": False,
                "count": len(grouped_data),
                "invalid_emails": invalid_count,
                "preview": [],  # Aperçu vide si la validation échoue
                "errors": [],
                "formateurs_validation": validation_result["report"],
            }

        logger.info("Tous les formateurs ont été validés avec succès")
        return {
            "success": True,
            "count": len(grouped_data),
            "invalid_emails": invalid_count,
            "preview": grouped_data,
            "errors": [],
            "formateurs_validation": None,
        }


    def confirmer_import(self, data: list[CSVRowData], current_user=None) -> dict:
        """
        Enregistre les données CSV prévisualisées dans MongoDB.

        Mode normal : les groupes sont traités dans une transaction MongoDB (replica set requis,
        --replSet rs0 dans docker-compose). Sans replica set, ou avec DISABLE_TRANSACTIONS, le lot est
        rejoué sans transaction.

        Une erreur de ligne ou de groupe ne fait pas échouer le lot : elle est consignée dans
        summary["errors"] et l'import continue, donc la transaction n'annule pas ce qui a réussi.
        De plus, les formés sont créés par UserCRUD.creer_utilisateur, hors de la session : seules la recherche
        du formateur et l'écriture du groupe passent par la transaction.
        """
        if not data:
            journaliser_operation_fichier("import", error="empty_data")
            raise ValidationException(
                "Aucune donnée à importer",
                log_details="Empty data provided for import",
            )

        # data est une List[CSVRowData] quand l'appel vient de l'endpoint HTTP (déjà
        # validée par Pydantic, voir csv_import.py). Les appelants directs/internes
        # (ex. : les tests réutilisant la sortie brute de traiter_apercu) peuvent encore passer
        # de simples dicts, donc on accepte les deux plutôt que de forcer chaque appelant à passer par
        # CSVRowData explicitement.
        normalized_data = []
        for row in data:
            if isinstance(row, CSVRowData):
                normalized_data.append(row.model_dump())
            else:
                normalized_data.append(row)
        data = normalized_data

        logger.info("Début de CSV confirmer_import - lignes=%d", len(data))
        db = self.db
        users_col = db.users_db
        group_col = db.group_db
        client = self.client
        summary = {"users": 0, "groups": 0, "errors": [], "emails_sent": 0, "activation_links": []}

        try:
            groups_dict = self._grouper_par_groupe(data, summary)
            logger.info("Regroupé en %d groupe(s)", len(groups_dict))

            # Extrait tous les emails des formés pour vérifier leur existence (opération par lot, pas de N+1)
            all_eleve_emails = set()
            for group_data in groups_dict.values():
                for eleve_row in group_data.get("eleves", []):
                    email = eleve_row.get("Eleve_Mail", "").strip().lower()
                    if email:
                        all_eleve_emails.add(email)

            # Récupère par lot les formés existants - REQUÊTE UNIQUE, pas de N+1
            existing_eleves = {}
            if all_eleve_emails:
                for existing in users_col.find({"email": {"$in": list(all_eleve_emails)}}):
                    existing_eleves[existing["email"]] = existing
                logger.debug(f"Trouvé {len(existing_eleves)} formé(s) existant(s) par la requête groupée")

            # Instantané des groupes et des erreurs, pour une reprise sans transaction : les écritures de
            # groupe de la transaction sont annulées, ses erreurs seront reproduites par la reprise.
            base_summary = {
                "groups": summary["groups"],
                "errors": list(summary["errors"]),
            }

            disable_transactions = os.getenv("DISABLE_TRANSACTIONS", "").strip().lower() in ("1", "true", "yes")

            try:
                if disable_transactions:
                    raise RuntimeError("Transactions désactivées par DISABLE_TRANSACTIONS")

                # Démarre une transaction MongoDB pour l'atomicité
                with client.start_session() as session, session.start_transaction():
                    for groupe, group_data in groups_dict.items():
                        logger.debug("Traitement du groupe '%s' avec formateur=%s formés=%d",
                                   groupe,
                                   bool(group_data.get("formateur")),
                                   len(group_data.get("eleves", [])),
                        )
                        self._traiter_groupe(
                            groupe, group_data, users_col, group_col,
                            existing_eleves, summary, session, current_user
                        )
            except Exception as tx_error:
                # Si la transaction échoue (ex. : pas de replica set), on réessaie sans transaction.
                if disable_transactions or "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                    logger.warning("Échec de la transaction, nouvelle tentative sans transaction : %s", tx_error)

                    # Les groupes écrits dans la transaction sont annulés : on remet leur compteur et les
                    # erreurs à l'état d'avant. Les formés, eux, sont créés hors transaction et existent
                    # déjà : on garde leur compteur, leurs liens d'activation et le cache existing_eleves,
                    # sinon la reprise les croirait absents et les laisserait hors du groupe.
                    summary["groups"] = base_summary["groups"]
                    summary["errors"] = list(base_summary["errors"])

                    for groupe, group_data in groups_dict.items():
                        logger.debug("Traitement du groupe '%s' avec formateur=%s formés=%d (sans transaction)",
                                   groupe,
                                   bool(group_data.get("formateur")),
                                   len(group_data.get("eleves", [])),
                        )
                        self._traiter_groupe(
                            groupe, group_data, users_col, group_col,
                            existing_eleves, summary, None, current_user
                        )
                else:
                    raise

            logger.info(
                "Import CSV terminé : utilisateurs=%d groupes=%d erreurs=%d emails_envoyés=%d",
                summary["users"], summary["groups"], len(summary["errors"]), summary["emails_sent"]
            )

        except Exception as e:
            # VOLONTAIRE : capture large pour la robustesse pendant l'import CSV par lot
            # Garantit que l'import peut signaler des erreurs sans interrompre tout le lot
            logger.exception("Exception non gérée pendant l'import CSV")
            summary["errors"].append(CSVError(
                field="system",
                error_message=f"Exception non gérée pendant l'import : {e!s}"
            ))

        # Convertit les erreurs texte en objets CSVError
        csv_errors = []
        for error_msg in summary.get("errors", []):
            if isinstance(error_msg, CSVError):
                csv_errors.append(error_msg)
            else:
                # Ancien format : si jamais une chaîne passe au travers, on l'enveloppe
                csv_errors.append(CSVError(field="unknown", error_message=str(error_msg)))

        return CSVImportResponse(
            success=not csv_errors,
            users=summary["users"],
            groups=summary["groups"],
            emails_sent=summary["emails_sent"],
            activation_links=summary["activation_links"],
            errors=csv_errors
        )


    def _verifier_format_fichier(self, filename: str) -> None:
        if not filename or not filename.lower().endswith(".csv"):
            journaliser_operation_fichier("upload", filename, error="invalid_format")
            raise InvalidFileException(
                "Le fichier doit être au format CSV (.csv)",
                log_details=f"Invalid file format: {filename}",
            )

    def _verifier_taille_fichier(self, filename: str, content: bytes) -> None:
        if len(content) > MAX_FILE_SIZE_BYTES:
            journaliser_operation_fichier("upload", filename, size=len(content), error="file_too_large")
            raise InvalidFileException(f"Fichier trop volumineux (maximum {MAX_FILE_SIZE_MB} Mo)")


    def _analyser_csv(self, filename: str, content: bytes) -> pd.DataFrame:
        """
        Analyse le CSV : encodage et séparateur détectés automatiquement.

        Encodage : essaie dans l'ordre utf-8-sig, utf-8, cp1252 puis latin-1 ; en cas d'erreur de
        décodage ou d'analyse, passe à l'encodage suivant (cp1252 couvre les fichiers Excel français).

        Séparateur : détecté par csv.Sniffer sur le premier Ko du texte ; repli sur la virgule si la
        détection échoue.

        Lève InvalidFileException si aucun encodage ne convient ou si le fichier est vide.
        """
        # Fichier vide (ou seulement la marque d'encodage UTF-8) : inutile d'essayer les encodages
        if not content.lstrip(b"\xef\xbb\xbf").strip():
            journaliser_operation_fichier("parse", filename, error="empty_file")
            raise InvalidFileException("Le fichier CSV est vide")

        # Essaie d'abord UTF-8, puis se replie sur cp1252
        encodings = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]
        df = None

        for encoding in encodings:
            try:
                logger.debug(f"Tentative d'analyse du CSV avec l'encodage {encoding} en cours")

                # Décode les octets en texte
                try:
                    text = content.decode(encoding)
                except UnicodeDecodeError as e:
                    logger.debug(f"Échec de l'encodage {encoding} : {e}")
                    continue

                # Détecte automatiquement le séparateur
                sample = text[:1024]  # Échantillon du premier 1 Ko
                sniffer = csv.Sniffer()
                try:
                    delimiter = sniffer.sniff(sample).delimiter
                    logger.debug(f"Délimiteur détecté automatiquement : {delimiter!r}")
                except csv.Error:
                    logger.debug("Impossible de détecter le délimiteur automatiquement, utilisation de la virgule")
                    delimiter = ","

                # Analyse le CSV avec le délimiteur détecté
                df = pd.read_csv(io.BytesIO(content), encoding=encoding, delimiter=delimiter)
                logger.info(f"CSV analysé avec succès avec l'encodage {encoding} et le délimiteur {delimiter!r}")
                # Sortie de boucle (et non return) : le contrôle « fichier sans ligne » ci-dessous doit s'appliquer
                break

            except pd.errors.EmptyDataError:
                logger.warning(f"Le CSV semble vide avec {encoding}")
                continue
            except pd.errors.ParserError as e:
                logger.debug(f"Erreur d'analyse avec {encoding} : {e}")
                continue
            except Exception as e:  # noqa: BLE001
                # VOLONTAIRE : capture large pour le repli de détection d'encodage
                # Essaie l'encodage suivant si une erreur inconnue survient pendant l'analyse
                logger.debug(f"Erreur d'analyse avec {encoding} : {e}")
                continue

        # Si tous les encodages ont échoué
        if df is None:
            journaliser_operation_fichier("parse", filename, error="encoding_error")
            raise InvalidFileException(
                "Impossible de lire le fichier CSV : encodage non pris en charge. Enregistrez-le en UTF-8 ou en Windows (cp1252)",
                log_details=f"CSV parsing failed for {filename} with all attempted encodings",
            )

        # Gère le cas d'un CSV vide
        if df.empty:
            journaliser_operation_fichier("parse", filename, error="empty_file")
            raise InvalidFileException(
                "Le fichier CSV ne contient aucune ligne de données",
                log_details=f"CSV is empty: {filename}",
            )

        return df


    def _verifier_colonnes(self, filename: str, df: pd.DataFrame) -> None:
        missing = []
        for c in CSV_REQUIRED_COLUMNS:
            if c not in df.columns:
                missing.append(c)
        if missing:
            journaliser_operation_fichier("validate", filename, error="missing_columns")
            raise ValidationException(
                f"Colonnes obligatoires manquantes : {', '.join(missing)}",
                log_details=f"Missing columns in CSV: {missing}",
            )


    def _verifier_un_formateur_par_groupe(self, filename: str, df: pd.DataFrame) -> None:
        """
        Refuse un fichier où un même groupe cite plusieurs formateurs différents.

        Un groupe n'a qu'un formateur : sans ce contrôle, un seul serait retenu et les autres
        ignorés sans prévenir. Une même adresse répétée sur plusieurs lignes est acceptée.
        """
        formateurs_par_groupe: dict[str, list[str]] = {}
        for groupe, email in zip(df["Groupe"], df["Formateur_mail"]):
            if groupe and email:
                emails = formateurs_par_groupe.setdefault(groupe, [])
                if email not in emails:
                    emails.append(email)
        conflits = {groupe: emails for groupe, emails in formateurs_par_groupe.items() if len(emails) > 1}
        if conflits:
            journaliser_operation_fichier("validate", filename, error="multiple_formateurs")
            detail = " ; ".join(f"{groupe} ({', '.join(emails)})" for groupe, emails in conflits.items())
            raise ValidationException(
                f"Un seul formateur par groupe. Plusieurs formateurs pour : {detail}",
                log_details=f"Multiple formateurs per group: {conflits}",
            )

    def _nettoyer_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.dropna(how="all")
        df = df.fillna("")
        df = df.apply(lambda x: x.str.strip() if x.dtype == "object" else x)

        df["Groupe"] = df["Groupe"].replace("", float("nan")).ffill().fillna("")

        df["Formateur_NOM"] = df["Formateur_NOM"].str.upper()
        df["Eleve_NOM"] = df["Eleve_NOM"].str.upper()
        df["Formateur_Prénom"] = df["Formateur_Prénom"].str.title()
        df["Eleve_Prenom"] = df["Eleve_Prenom"].str.title()
        df["Formateur_mail"] = df["Formateur_mail"].str.lower()
        df["Eleve_Mail"] = df["Eleve_Mail"].str.lower()

        df["formateur_email_error"] = ~df["Formateur_mail"].str.match(EMAIL_REGEX)
        df["email_error"] = ~df["Eleve_Mail"].str.match(EMAIL_REGEX)
        return df

    def _grouper_lignes(self, df: pd.DataFrame) -> list:
        grouped_data = []
        seen_groups: set = set()

        for _, row in df.iterrows():
            groupe = row.get("Groupe", "").strip()
            if not groupe:
                continue

            # Le formateur est pris sur la première ligne du groupe qui en indique un
            if groupe not in seen_groups:
                formateur_email = row.get("Formateur_mail", "").strip()
                if formateur_email:
                    seen_groups.add(groupe)
                    grouped_data.append({
                        "Groupe": groupe,
                        "Formateur_NOM": row.get("Formateur_NOM", ""),
                        "Formateur_Prénom": row.get("Formateur_Prénom", ""),
                        "Formateur_mail": formateur_email,
                        "Eleve_NOM": row.get("Eleve_NOM", ""),
                        "Eleve_Prenom": row.get("Eleve_Prenom", ""),
                        "Eleve_Mail": row.get("Eleve_Mail", ""),
                        "formateur_email_error": row.get("formateur_email_error", False),
                        "email_error": row.get("email_error", False),
                        "type": "formateur",
                    })

            eleve_email = row.get("Eleve_Mail", "").strip()
            if eleve_email:
                grouped_data.append({
                    "Groupe": groupe,
                    "Formateur_NOM": "",
                    "Formateur_Prénom": "",
                    "Formateur_mail": "",
                    "Eleve_NOM": row.get("Eleve_NOM", ""),
                    "Eleve_Prenom": row.get("Eleve_Prenom", ""),
                    "Eleve_Mail": eleve_email,
                    "formateur_email_error": False,
                    "email_error": row.get("email_error", False),
                    "type": "eleve",
                })

        return grouped_data


    def _verifier_formateurs(self, grouped_data: list[dict], current_user=None) -> dict:
        """
        Vérifie que tous les formateurs du CSV existent dans la collection users_db.
        Vérifie aussi que les formateurs appartiennent au même organisme que current_user
        (sauf si current_user est SuperAdmin).

        Renvoie un dict avec :
        - success: bool
        - missing_count: int
        - affected_eleves: int
        - report: FormateursValidationReport (si des formateurs manquants/non autorisés sont trouvés)

        Schéma : reprend la validation à blanc des scripts de migration avant d'appliquer les changements.
        Si un formateur est manquant ou non autorisé, l'import est rejeté dès l'étape d'aperçu.
        """

        # Extrait les emails de formateur uniques des données groupées
        formateur_emails_to_groups: dict = {}  # email -> {groupe -> nombre_de_formes}
        formateur_noms: dict = {}  # email -> (nom, prénom) lus dans le CSV, pour pré-remplir la création

        for row in grouped_data:
            if row.get("type") == "formateur":
                formateur_email = row.get("Formateur_mail", "").strip().lower()
                groupe = row.get("Groupe", "").strip()

                if formateur_email and groupe:
                    # Cellule vide : pandas peut donner NaN (float), d'où le test isinstance
                    nom = row.get("Formateur_NOM")
                    nom = nom.strip() if isinstance(nom, str) else ""
                    prenom = row.get("Formateur_Prénom")
                    prenom = prenom.strip() if isinstance(prenom, str) else ""
                    if (nom or prenom) and formateur_email not in formateur_noms:
                        formateur_noms[formateur_email] = (nom, prenom)
                    if formateur_email not in formateur_emails_to_groups:
                        formateur_emails_to_groups[formateur_email] = {}
                    if groupe not in formateur_emails_to_groups[formateur_email]:
                        formateur_emails_to_groups[formateur_email][groupe] = 0

        # Compte les formés par groupe
        eleves_per_groupe: dict = {}  # groupe -> nombre
        for row in grouped_data:
            if row.get("type") == "eleve":
                groupe = row.get("Groupe", "").strip()
                if groupe:
                    eleves_per_groupe[groupe] = eleves_per_groupe.get(groupe, 0) + 1

        # Récupère les formateurs en base par lot
        unique_emails = list(formateur_emails_to_groups.keys())
        if not unique_emails:
            # Aucun formateur dans le CSV
            logger.debug("Aucun formateur trouvé dans les données du CSV")
            return {"success": True, "missing_count": 0, "affected_eleves": 0, "report": None}

        users_col = self.db.users_db
        existing_formateurs_dict = {}  # email (minuscule) -> {"organism_id": str, "user_doc": dict}
        for user in users_col.find({"email": {"$in": unique_emails}}):
            email_lower = user["email"].lower()
            existing_formateurs_dict[email_lower] = {
                "organism_id": user.get("organism_id"),
                "user_doc": user,
            }

        logger.debug(f"Trouvé {len(existing_formateurs_dict)} formateur(s) existant(s) sur {len(unique_emails)}")

        # Identifie les formateurs manquants ou non autorisés
        missing_formateurs = []
        total_affected_eleves = 0
        total_affected_groups = 0

        for formateur_email in unique_emails:
            groups_data = formateur_emails_to_groups[formateur_email]

            # Vérifie d'ABORD si le formateur est manquant ou non autorisé (avant de compter)
            is_invalid = False
            error_reason = None

            if formateur_email not in existing_formateurs_dict:
                # Formateur introuvable en base
                is_invalid = True
                error_reason = "not_found"
            elif current_user and "SuperAdmin" not in (current_user.roles or []):
                # Le formateur existe mais on vérifie la correspondance d'organisme (sauf SuperAdmin)
                formateur_org_id = existing_formateurs_dict[formateur_email].get("organism_id")
                if str(formateur_org_id) != str(current_user.organism_id):
                    is_invalid = True
                    error_reason = "wrong_organization"

            if not is_invalid:
                roles_du_compte = existing_formateurs_dict[formateur_email]["user_doc"].get("roles") or []
                if "Formateur" not in roles_du_compte:
                    # Le compte existe mais n'est pas Formateur (Formé, Admin...) : refusé, comme à la confirmation
                    is_invalid = True
                    error_reason = "not_formateur"

            # Ne construit affected_groups_list et ne compte que si le formateur est invalide
            if is_invalid:
                affected_groups_list = []
                formateur_total_eleves = 0

                for groupe_name in groups_data:
                    eleve_count = eleves_per_groupe.get(groupe_name, 0)
                    if eleve_count > 0:
                        affected_groups_list.append(
                            AffectedGroup(groupe_name=groupe_name, eleve_count=eleve_count)
                        )
                        formateur_total_eleves += eleve_count
                        total_affected_groups += 1

                if affected_groups_list:
                    missing_formateurs.append(
                        FormateursValidationError(
                            formateur_email=formateur_email,
                            formateur_nom=formateur_noms.get(formateur_email, ("", ""))[0],
                            formateur_prenom=formateur_noms.get(formateur_email, ("", ""))[1],
                            affected_groups=affected_groups_list,
                            total_eleves=formateur_total_eleves,
                            reason=error_reason,
                        )
                    )
                    total_affected_eleves += formateur_total_eleves
                    logger.debug(f"Échec de la validation du formateur {formateur_email} : {error_reason}")

        if missing_formateurs:
            report = FormateursValidationReport(
                missing_formateurs=missing_formateurs,
                total_missing_formateurs=len(missing_formateurs),
                total_affected_eleves=total_affected_eleves,
                total_affected_groups=total_affected_groups,
            )
            logger.warning(
                f"Échec de la validation des formateurs : {len(missing_formateurs)} formateur(s) refusé(s), "
                f"{total_affected_eleves} formé(s) dans {total_affected_groups} groupe(s) concerné(s)"
            )
            return {
                "success": False,
                "missing_count": len(missing_formateurs),
                "affected_eleves": total_affected_eleves,
                "report": report,
            }

        return {"success": True, "missing_count": 0, "affected_eleves": 0, "report": None}


    def _grouper_par_groupe(self, data: list[dict], summary: dict) -> dict:
        groups_dict: dict = {}
        for row in data:
            groupe = row.get("Groupe", "").strip()
            if not groupe:
                summary["errors"].append(CSVError(
                    field="Groupe",
                    error_message="Le nom du groupe est obligatoire"
                ))
                continue
            if groupe not in groups_dict:
                groups_dict[groupe] = {"formateur": None, "eleves": []}
            row_type = row.get("type", "unknown")
            if row_type == "formateur":
                groups_dict[groupe]["formateur"] = row
            elif row_type == "eleve":
                groups_dict[groupe]["eleves"].append(row)
        return groups_dict

    def _traiter_groupe(self, groupe: str, group_data: dict, users_col, group_col, existing_eleves: dict, summary: dict, session, current_user=None) -> None:
        """
        Traite un groupe : formateur, formés, puis écriture du groupe.

        Utilise le cache existing_eleves pour éviter les requêtes N+1.
        Toute erreur est consignée dans summary["errors"] sans être relancée : un groupe en erreur
        n'interrompt pas le lot. La session n'est transmise qu'à la recherche du formateur et à
        l'écriture du groupe ; les formés sont créés hors transaction.
        """
        try:
            logger.debug("Début de _traiter_groupe : %s", groupe)
            formateur_row = group_data["formateur"]
            eleves = group_data["eleves"]

            if not formateur_row:
                summary["errors"].append(CSVError(
                    field="Formateur",
                    error_message="Aucun formateur trouvé pour ce groupe",
                    row_context=f"Groupe: {groupe}"
                ))
                return

            formateur_email = formateur_row.get("Formateur_mail", "").strip().lower()
            if not valider_email(formateur_email):
                summary["errors"].append(CSVError(
                    field="Formateur_mail",
                    error_message="Format d'email invalide",
                    row_context=f"Groupe: {groupe}, Email: {formateur_email}"
                ))
                return

            # Utilise la session pour la prise en charge des transactions
            formateur = users_col.find_one({"email": formateur_email}, session=session)
            if not formateur:
                summary["errors"].append(CSVError(
                    field="Formateur_mail",
                    error_message="Le formateur n'existe pas (créez-le d'abord)",
                    row_context=f"Groupe: {groupe}, Email: {formateur_email}"
                ))
                return

            org_id = formateur.get("organism_id")
            if not org_id:
                summary["errors"].append(CSVError(
                    field="Formateur_mail",
                    error_message="Aucun organisme n'est affecté au formateur",
                    row_context=f"Groupe: {groupe}, Email: {formateur_email}"
                ))
                return

            if current_user and "SuperAdmin" not in (current_user.roles or []) and str(org_id) != str(current_user.organism_id):
                summary["errors"].append(CSVError(
                    field="Formateur_mail",
                    error_message="Le formateur appartient à un autre organisme",
                    row_context=f"Groupe: {groupe}, Email: {formateur_email}"
                ))
                return

            if "Formateur" not in (formateur.get("roles") or []):
                summary["errors"].append(CSVError(
                    field="Formateur_mail",
                    error_message="Ce compte n'a pas le rôle Formateur",
                    row_context=f"Groupe: {groupe}, Email: {formateur_email}"
                ))
                return

            group_user_ids = [str(formateur["_id"])]

            for eleve_row in eleves:
                logger.debug("Traitement de la ligne du formé pour le groupe %s : %s", groupe, eleve_row.get("Eleve_Mail"))
                eleve_id = self._trouver_ou_creer_eleve(eleve_row, groupe, org_id, users_col, existing_eleves, summary, session)
                # Un email en double dans le CSV ne doit pas donner un membre en double
                if eleve_id and str(eleve_id) not in group_user_ids:
                    group_user_ids.append(str(eleve_id))

            self._creer_ou_mettre_a_jour_groupe(groupe, org_id, group_user_ids, group_col, summary, session)

        except Exception:
            # VOLONTAIRE : capture large pour le traitement d'un groupe par ligne
            # Un groupe en erreur ne doit pas interrompre tout le lot d'import
            logger.exception("Erreur inattendue lors du traitement du groupe '%s'", groupe)
            summary["errors"].append(CSVError(
                field="Groupe",
                error_message="Erreur inattendue lors du traitement du groupe",
                row_context=f"Groupe: {groupe}"
            ))


    def _trouver_ou_creer_eleve(self, eleve_row: dict, groupe: str, org_id, users_col, existing_eleves: dict, summary: dict, session):
        """
        Trouve ou crée un formé en utilisant le cache existing_eleves (pas de N+1).

        Renvoie l'ObjectId du formé, ou None en cas d'erreur.
        """
        eleve_email = eleve_row.get("Eleve_Mail", "").strip().lower()

        if not eleve_email:
            summary["errors"].append(CSVError(
                field="Eleve_Mail",
                error_message="L'email du formé est obligatoire",
                row_context=f"Groupe: {groupe}"
            ))
            return None

        if not valider_email(eleve_email):
            summary["errors"].append(CSVError(
                field="Eleve_Mail",
                error_message="Format d'email invalide",
                row_context=f"Groupe: {groupe}, Email: {eleve_email}"
            ))
            return None

        try:
            # Vérifie d'abord le cache (la récupération par lot est déjà faite)
            if eleve_email in existing_eleves:
                eleve_existant = existing_eleves[eleve_email]
                # Un compte d'un autre organisme ne doit jamais entrer dans ce groupe
                if str(eleve_existant.get("organism_id")) != str(org_id):
                    logger.warning(
                        "Formé %s refusé pour le groupe %s : il appartient à un autre organisme",
                        eleve_email, groupe,
                    )
                    summary["errors"].append(CSVError(
                        field="Eleve_Mail",
                        error_message="Le formé appartient à un autre organisme",
                        row_context=f"Groupe: {groupe}, Email: {eleve_email}"
                    ))
                    return None
                logger.debug(f"Le formé {eleve_email} existe dans le cache, id={eleve_existant['_id']}")
                return eleve_existant["_id"]

            # Absent du cache, crée un nouveau formé via UserCRUD pour une validation cohérente
            logger.debug("Création d'un nouveau formé : %s (groupe=%s) via UserCRUD", eleve_email, groupe)

            try:
                nom = (eleve_row.get("Eleve_NOM") or "").strip()
                prenom = (eleve_row.get("Eleve_Prenom") or "").strip()
                user_create = UserCreate(
                    email=eleve_email,
                    organism_id=str(org_id),
                    roles=["Formé"],
                    nom=nom,
                    prenom=prenom,
                )
                created_user = self.user_crud.creer_utilisateur(user_create)
                summary["users"] += 1

                # Met en cache le formé nouvellement créé
                existing_eleves[eleve_email] = dict(created_user, organism_id=str(org_id))

                # Envoi de mail désactivé (MAIL_ENABLED) : personne ne recevrait le lien, on le remet
                # à l'administrateur qui a confirmé l'import pour qu'il le transmette au formé.
                if not est_mail_active():
                    summary["activation_links"].append(CSVActivationLink(
                        email=eleve_email,
                        nom=nom,
                        prenom=prenom,
                        activation_path=construire_chemin_activation(eleve_email),
                    ))
                    return created_user["_id"]

                # Envoi de mail activé : le même mail de mot de passe que pour un utilisateur créé à la main.
                # Un échec d'envoi est journalisé par UserService et ne bloque pas l'import.
                if self.user_service.envoyer_mail_reinitialisation_mot_de_passe(eleve_email):
                    summary["emails_sent"] += 1

                return created_user["_id"]

            except DuplicateResourceException as e:
                # Compte créé entre la lecture groupée et cette création (par exemple pendant une tentative
                # en transaction qui a échoué) : on le relit et on le rattache au groupe s'il est du même organisme.
                existant = users_col.find_one({"email": eleve_email})
                if existant and str(existant.get("organism_id")) == str(org_id):
                    logger.info("Le formé %s existe déjà dans l'organisme, rattaché au groupe %s", eleve_email, groupe)
                    existing_eleves[eleve_email] = existant
                    return existant["_id"]
                logger.warning(f"Le formé {eleve_email} existe déjà (doublon) : {e!s}")
                summary["errors"].append(CSVError(
                    field="Eleve_Mail",
                    error_message="Le formé appartient à un autre organisme" if existant else "Le formé existe déjà",
                    row_context=f"Groupe: {groupe}, Email: {eleve_email}"
                ))
                return None
            except DatabaseException as e:
                logger.error(f"Erreur de base de données lors de la création du formé {eleve_email} : {e!s}")
                summary["errors"].append(CSVError(
                    field="Eleve_Mail",
                    error_message=f"Erreur de base de données lors de la création du formé : {e!s}",
                    row_context=f"Groupe: {groupe}, Email: {eleve_email}"
                ))
                return None
            except PyMongoError as e:
                logger.error(f"Erreur MongoDB lors de la création du formé {eleve_email} : {e!s}")
                summary["errors"].append(CSVError(
                    field="Eleve_Mail",
                    error_message="Erreur MongoDB lors de la création du formé",
                    row_context=f"Groupe: {groupe}, Email: {eleve_email}"
                ))
                return None

        except Exception:
            # VOLONTAIRE : capture large pour la création d'un formé par ligne
            # Un formé en erreur ne doit pas interrompre tout le lot d'import
            logger.exception("Erreur lors de la création/récupération du formé %s pour le groupe %s", eleve_email, groupe)
            summary["errors"].append(CSVError(
                field="Eleve_Mail",
                error_message="Erreur lors de la création du formé",
                row_context=f"Groupe: {groupe}, Email: {eleve_email}"
            ))
            return None

    def _creer_ou_mettre_a_jour_groupe(self, groupe: str, org_id, group_user_ids: list, group_col, summary: dict, session=None) -> None:
        """Upsert du groupe, dans la session de la transaction si elle est fournie.

        Les membres du fichier sont AJOUTÉS au groupe ($addToSet) : un réimport ne retire personne
        (membre ajouté à la main, ligne en erreur). Les retraits se font dans Gestion des groupes.
        """
        try:
            result = group_col.update_one(
                {"name": groupe, "organism_id": str(org_id)},
                {
                    "$setOnInsert": {
                        "organism_id": str(org_id),
                        "created_at": datetime.now(timezone.utc),
                    },
                    "$addToSet": {"membres": {"$each": group_user_ids}},
                    "$set": {"updated_at": datetime.now(timezone.utc)},
                },
                upsert=True,
                collation={"locale": "fr", "strength": 2},
                session=session,
            )
            if result.upserted_id:
                summary["groups"] += 1
                logger.info(f"Groupe '{groupe}' créé avec {len(group_user_ids)} membre(s)")
            else:
                logger.info(f"Groupe '{groupe}' mis à jour : {len(group_user_ids)} membre(s) du fichier ajouté(s) s'ils n'y étaient pas")
        except Exception as e:  # noqa: BLE001
            # VOLONTAIRE : capture large pour l'upsert d'un groupe par ligne
            # Une opération de groupe en erreur ne doit pas interrompre tout le lot d'import
            logger.error(f"Erreur lors de la création/mise à jour du groupe '{groupe}' : {e}")
            summary["errors"].append(CSVError(
                field="Groupe",
                error_message="Erreur lors de la création/mise à jour du groupe",
                row_context=f"Groupe: {groupe}"
            ))
