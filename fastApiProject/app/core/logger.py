"""
Configuration de journalisation structurée pour l'application.
"""

import logging
import logging.handlers
import os
from contextvars import ContextVar
from datetime import datetime, timezone

# ID par requête, injecté par le middleware
request_id_var: ContextVar[str] = ContextVar('request_id', default='-')

# Crée le dossier de logs s'il n'existe pas
LOGS_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'logs')

class JSONFormatter(logging.Formatter):
    """Formate les logs en JSON pour une meilleure exploitation."""

    def format(self, record: logging.LogRecord) -> str:
        import json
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
        os.makedirs(LOGS_DIR, exist_ok=True)
        log_file = os.path.join(LOGS_DIR, 'app.log')
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10 Mo
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(JSONFormatter())
        logger.addHandler(file_handler)
    except OSError as e:
        logger.warning("File logging disabled (%s), stdout only", e)

    return logger


# Logger de l'application
app_logger = get_logger('app')
