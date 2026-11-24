"""Rotation quotidienne des journaux : un seul gestionnaire partagé, conservation de 183 jours."""
import logging
import logging.handlers
from datetime import datetime, timedelta, timezone

from app.core.logger import (
    JOURS_CONSERVATION_JOURNAUX,
    RotationParDate,
    get_logger,
)


def _jour(decalage_jours: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=decalage_jours)).strftime("%Y-%m-%d")


def test_la_conservation_est_de_six_mois():
    assert JOURS_CONSERVATION_JOURNAUX == 183


def test_tous_les_loggers_partagent_le_meme_gestionnaire_de_fichier():
    premier = get_logger("test_rotation.premier")
    second = get_logger("test_rotation.second")
    fichiers_1 = [h for h in premier.handlers if isinstance(h, RotationParDate)]
    fichiers_2 = [h for h in second.handlers if isinstance(h, RotationParDate)]
    assert len(fichiers_1) == 1
    assert len(fichiers_2) == 1
    assert fichiers_1[0] is fichiers_2[0]


def test_la_purge_supprime_seulement_les_fichiers_dates_trop_vieux(tmp_path):
    jours = JOURS_CONSERVATION_JOURNAUX
    for nom in (
        f"app.log.{_jour(jours + 1)}",  # trop vieux
        f"app.log.{_jour(jours - 1)}",  # encore conservé
        f"app.log.{_jour(0)}",          # récent
        "app.log.1",                    # ancien nommage par taille : ignoré
        "autre.log.2000-01-01",         # autre fichier : ignoré
    ):
        (tmp_path / nom).write_text("x", encoding="utf-8")
    (tmp_path / "app.log").write_text("x", encoding="utf-8")

    gestionnaire = RotationParDate(str(tmp_path / "app.log"), jours)
    try:
        a_supprimer = [p.rsplit("/", 1)[-1] for p in gestionnaire.getFilesToDelete()]
    finally:
        gestionnaire.close()

    assert a_supprimer == [f"app.log.{_jour(jours + 1)}"]


def test_le_gestionnaire_tourne_a_minuit_utc(tmp_path):
    gestionnaire = RotationParDate(str(tmp_path / "app.log"), JOURS_CONSERVATION_JOURNAUX)
    try:
        assert isinstance(gestionnaire, logging.handlers.TimedRotatingFileHandler)
        assert gestionnaire.when == "MIDNIGHT"
        assert gestionnaire.utc is True
    finally:
        gestionnaire.close()
