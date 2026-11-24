"""
Configuration de journalisation structurée pour l'application.
"""

import json
import logging
import logging.handlers
import os
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone

# ID par requête, injecté par le middleware
request_id_var: ContextVar[str] = ContextVar('request_id', default='-')

# Crée le dossier de logs s'il n'existe pas
LOGS_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'logs')

# Durée de conservation des journaux : 6 mois (183 jours), pour limiter la durée de
# conservation des adresses e-mail qu'ils contiennent (RGPD).
JOURS_CONSERVATION_JOURNAUX = 183

class JSONFormatter(logging.Formatter):
    """Formate les logs en JSON pour une meilleure exploitation."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'request_id': request_id_var.get(),
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }

        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)

        return json.dumps(log_data)


class ConsoleFormatter(logging.Formatter):
    """Formateur console : un message = une ligne.

    Les retours à la ligne présents dans le message (valeur saisie par un utilisateur, par exemple
    un identifiant de connexion) sont échappés pour empêcher de forger de fausses lignes de journal.
    La trace d'une exception, ajoutée après le message, reste sur plusieurs lignes.
    """

    def formatMessage(self, record: logging.LogRecord) -> str:
        return super().formatMessage(record).replace("\r", "\\r").replace("\n", "\\n")


class RotationParDate(logging.handlers.TimedRotatingFileHandler):
    """Un fichier par jour (UTC, à minuit), supprimé au-delà de la durée de conservation.

    Le fichier du jour D est renommé `app.log.AAAA-MM-JJ` (la date du jour qu'il contient).
    Les fichiers plus vieux que `jours_conservation` jours sont supprimés à chaque rotation,
    d'après la date dans leur nom (et non d'après leur nombre : les jours sans journal ne
    prolongent pas la conservation).
    """

    def __init__(self, filename: str, jours_conservation: int):
        # backupCount doit rester > 0 pour que la classe parente appelle getFilesToDelete.
        super().__init__(
            filename,
            when='midnight',
            interval=1,
            backupCount=jours_conservation,
            encoding='utf-8',
            utc=True,
        )
        self.jours_conservation = jours_conservation

    def getFilesToDelete(self) -> list[str]:
        dossier, nom_base = os.path.split(self.baseFilename)
        limite = (datetime.now(timezone.utc) - timedelta(days=self.jours_conservation)).date()
        a_supprimer = []
        for nom in os.listdir(dossier):
            if not nom.startswith(nom_base + '.'):
                continue
            suffixe = nom[len(nom_base) + 1:]
            if len(suffixe) != 10:
                continue
            try:
                jour = date.fromisoformat(suffixe)
            except ValueError:
                continue
            if jour < limite:
                a_supprimer.append(os.path.join(dossier, nom))
        return a_supprimer


# Un seul gestionnaire de fichier partagé par tous les loggers : plusieurs gestionnaires
# sur le même fichier se disputeraient la rotation (fichier du jour écrasé).
_gestionnaire_fichier: RotationParDate | None = None


def _obtenir_gestionnaire_fichier() -> RotationParDate:
    global _gestionnaire_fichier
    if _gestionnaire_fichier is None:
        os.makedirs(LOGS_DIR, exist_ok=True)
        gestionnaire = RotationParDate(
            os.path.join(LOGS_DIR, 'app.log'),
            JOURS_CONSERVATION_JOURNAUX,
        )
        gestionnaire.setLevel(logging.DEBUG)
        gestionnaire.setFormatter(JSONFormatter())
        _gestionnaire_fichier = gestionnaire
    return _gestionnaire_fichier


def get_logger(name: str) -> logging.Logger:
    """Renvoie une instance de logger configurée."""
    logger = logging.getLogger(name)

    # Évite les gestionnaires en double et la propagation
    logger.propagate = False

    # Évite les gestionnaires en double - repartir de zéro en cas de rechargement
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)

    # Gestionnaire console
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)

    class RequestIdFilter(logging.Filter):
        def filter(self, record):
            record.request_id = request_id_var.get()
            return True

    console_handler.addFilter(RequestIdFilter())
    console_formatter = ConsoleFormatter(
        '%(asctime)s [%(request_id)s] - %(name)s - %(levelname)s - %(message)s'
    )
    console_handler.setFormatter(console_formatter)

    # Gestionnaire de fichier (format JSON)
    logger.addHandler(console_handler)
    try:
        logger.addHandler(_obtenir_gestionnaire_fichier())
    except OSError as e:
        logger.warning("File logging disabled (%s), stdout only", e)

    return logger
