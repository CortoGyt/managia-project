"""
Tests unitaires : envoi d'e-mails par Amazon SES (SESMailer).

Bilan de couverture du 11/12/2026 : l'envoi réel n'était jamais exécuté (les tests utilisent le mode « dry run »).
C'est pourtant par là que partent en prod les liens d'activation et de réinitialisation.
Le client boto3 est remplacé par une doublure : aucun appel à AWS.
"""
from unittest.mock import MagicMock

import pytest
from app.services.mailer import ses
from botocore.exceptions import ClientError


@pytest.fixture
def faux_client(monkeypatch):
    """Remplace boto3.client par une doublure ; garde les arguments de création du client."""
    client = MagicMock()
    client.send_email.return_value = {"MessageId": "id-test"}
    creation = MagicMock(return_value=client)
    monkeypatch.setattr(ses.boto3, "client", creation)
    return client, creation


def test_envoie_le_message_html_au_destinataire(faux_client):
    client, creation = faux_client
    mailer = ses.SESMailer(region="eu-west-3", source="no-reply@managia.test")

    reponse = mailer.send_email("anne@test.fr", "Activez votre compte", "<p>Lien</p>")

    assert reponse == {"MessageId": "id-test"}
    creation.assert_called_once_with("ses", region_name="eu-west-3")
    client.send_email.assert_called_once_with(
        Source="no-reply@managia.test",
        Destination={"ToAddresses": ["anne@test.fr"]},
        Message={
            "Subject": {"Data": "Activez votre compte", "Charset": "UTF-8"},
            "Body": {"Html": {"Data": "<p>Lien</p>", "Charset": "UTF-8"}},
        },
    )


def test_expediteur_et_region_lus_dans_l_environnement_et_expediteur_force(faux_client, monkeypatch):
    client, creation = faux_client
    monkeypatch.setenv("AWS_REGION", "eu-west-1")
    monkeypatch.setenv("SES_FROM_EMAIL", "contact@managia.test")
    mailer = ses.SESMailer()

    mailer.send_email("anne@test.fr", "Sujet", "<p>Corps</p>")
    mailer.send_email("anne@test.fr", "Sujet", "<p>Corps</p>", from_addr="factures@managia.test")

    creation.assert_called_once_with("ses", region_name="eu-west-1")
    expediteurs = [appel.kwargs["Source"] for appel in client.send_email.call_args_list]
    assert expediteurs == ["contact@managia.test", "factures@managia.test"]


def test_refus_d_aws_remonte_a_l_appelant(faux_client):
    """Adresse non vérifiée, quota dépassé… : l'erreur n'est pas avalée, l'appelant décide."""
    client, _ = faux_client
    client.send_email.side_effect = ClientError(
        {"Error": {"Code": "MessageRejected", "Message": "Email address is not verified."}}, "SendEmail"
    )
    mailer = ses.SESMailer(region="eu-west-3", source="no-reply@managia.test")

    with pytest.raises(ClientError):
        mailer.send_email("anne@test.fr", "Sujet", "<p>Corps</p>")
