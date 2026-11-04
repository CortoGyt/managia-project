# Tests de l'API ManagIA

Environ 1400 tests, tous en français. Ce fichier dit où chercher et quoi lancer.

## Lancer les tests

Depuis la racine du dépôt (`~/AI-Education-Suite`) :

```bash
pytest -q                                        # toute la suite (environ 3 minutes)
pytest -q fastApiProject/app/tests/unit_test     # unitaires seulement (plus rapide)
pytest -q $(ls fastApiProject/app/tests/*/test_factures_*.py)   # un domaine : tous les fichiers test_factures_*
pytest -q fastApiProject/app/tests/test_endpoint/test_auth_endpoints.py -v   # un seul fichier
```

Dans le conteneur : `docker compose -f docker-compose.local.yml exec fastapi python -m pytest /fastApiProject/app/tests/<chemin> -v` (voir `testcommand.md`).

## Attention : la suite efface la base de test

Au début de chaque session, `conftest.py` supprime entièrement la base MongoDB visée (fixture `wipe_test_database`). Garde-fou : elle refuse de le faire si le nom de la base (variable `MONGO_DB`) ne se termine pas par `_test`. Ne jamais contourner ce contrôle. Les tests d'émission de factures ont besoin d'un replica set (transactions) ; `REQUIRE_TRANSACTIONS=1` fait échouer la suite si le replica set n'est pas prêt.

## Les trois couches (dossiers)

| Dossier | Ce qu'on y teste | Base réelle utilisée par le test ? |
|---|---|---|
| `unit_test/` | Une fonction, un service ou un CRUD isolé, avec des faux (fakes) | Non |
| `test_integration/` | Plusieurs briques ensemble sur une vraie base : concurrence, index uniques, contrôle d'accès, archivage | Oui |
| `test_endpoint/` | Routes HTTP via le client de test : droits par rôle, codes de réponse, format de la réponse | Oui |

MongoDB doit tourner dans tous les cas, même pour `unit_test/` : des fixtures de session (dans `conftest.py`) préparent la base de test avant le premier test.

## Convention de nommage

`test_<domaine>_<sujet>.py`, en français et au pluriel (`utilisateurs`, `groupes`, `sessions`, `organismes`, `factures`, `videos`, `modeles`, `comparaisons`…). Le dossier donne la couche, donc le nom ne la répète pas (sauf pour distinguer deux fichiers du même sujet : `…_service`, `…_endpoints`, `…_integration`). Les noms de tests décrivent la règle vérifiée, par exemple `test_un_admin_ne_peut_pas_facturer_au_nom_d_un_autre_organisme`.

## Qui fait quoi (par préfixe de fichier)

| Préfixe | Ce que ça couvre |
|---|---|
| `test_sessions_*` | Sessions et templates : création, clonage, droits (RBAC), visibilité, fin de session, allocation de modèles, cohérence avec l'organisme |
| `test_organismes_*` | Organismes : CRUD, assignation d'un admin, suppression (avec dépendances, factures), informations légales |
| `test_groupes_*` | Groupes : création, membres, nom unique, suppression, RBAC, filtres du formateur |
| `test_contrats_*` | Contrats de l'API : identifiants renvoyés en chaîne (jamais d'ObjectId), 400 ou 404 plutôt que 500 sur une entrée invalide, pour les groupes, sessions, authentification, import CSV, organismes |
| `test_utilisateurs_*` | Utilisateurs : endpoints, gestion enrichie, matricule, suppression (retrait des groupes), jeux de données de QA |
| `test_csv_*` | Import CSV : validation, formateurs, doublons, liens d'activation, reprise après création du formateur |
| `test_factures_*` et `test_facturation_*` | Factures : modèle, calcul, HTML, PDF, service, émission (validation puis concurrence sur vraie base), endpoints ; facturation mensuelle depuis le registre de consommation |
| `test_consommation_*`, `test_budget_*`, `test_usage_*`, `test_reglages_*`, `test_videos_registre`, `test_videos_service_registre` | Registre de consommation, budget et plafonds par organisme, rapports d'usage, réglages (taux, marge, plafonds) |
| `test_droits_modeles_*`, `test_modeles_*`, `test_preferences_*` | Quels modèles voit chaque utilisateur (résolveur, application, régression), configuration des modèles, préférences d'organisme |
| `test_prompts_*`, `test_images_*`, `test_videos_*`, `test_comparaisons_*` | Générations et leur historique ; `…_controle_acces` = qui peut lire quoi |
| `test_auth_*`, `test_activation_*`, `test_mots_de_passe_*` | Connexion, activation par lien, mots de passe |
| `test_comments_*`, `test_documentation_*`, `test_errors_*` | Commentaires, documentation de l'API, format des erreurs |
| `test_mail*`, `test_eden_*` | Envoi d'e-mails (simulé), client EdenAI (réessais, statut vidéo) |
| Petits utilitaires | `test_date_utils`, `test_calendar_utils`, `test_iban_utils`, `test_siren_utils`, `test_monnaie_utils`, `test_numerotation`, `test_infos_legales_model` |

## Fixtures partagées (`conftest.py`)

- `app/tests/conftest.py` : base de test, `client`, `login_tokens`, `mongo_access`, `doc_tracker` (nettoie ce que le test a créé), fichiers CSV types.
- `test_endpoint/conftest.py` : en-têtes par rôle (`superadmin_headers`, `admin_headers`, `formateur_headers`, `student_headers`), fabriques `db_user_factory`, `db_group_factory`, `db_session_factory`.
- `test_integration/conftest.py` : mêmes en-têtes, plus `db_organisme_factory` et le faux EdenAI (`mock_edenai`).

L'envoi d'e-mails et les appels au fournisseur d'IA sont toujours simulés : aucun test n'envoie de vrai courrier ni ne consomme de crédits.

## Écrire ou modifier un test

1. Mettre le test dans le fichier de son domaine (voir le tableau), pas dans un nouveau fichier si un existant convient.
2. Choisir la couche la plus basse qui prouve la règle : unitaire avant intégration, intégration avant endpoint.
3. Un test = une règle, nommée par la règle. Éviter `pytest.skip` dans le corps d'un test : un test qui s'ignore tout seul masque une panne.
4. Tout test qui enchaîne des échecs de connexion doit viser une adresse inconnue ou un compte jetable (le délai après 5 échecs bloquerait les autres tests).
