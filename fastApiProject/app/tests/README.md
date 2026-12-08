# Tests de l'API ManagIA

Environ 1 300 tests, tous en français. Ce fichier dit où chercher et quoi lancer.

## Lancer les tests

Depuis la racine du dépôt (`~/AI-Education-Suite`) :

```bash
pytest -q                                        # toute la suite (environ 3 minutes)
pytest -q fastApiProject/app/tests/unit_test     # unitaires seulement (plus rapide)
pytest -q $(ls fastApiProject/app/tests/*/test_factures_*.py)   # un domaine : tous les fichiers test_factures_*
pytest -q fastApiProject/app/tests/test_endpoint/test_auth_endpoints.py -v   # un seul fichier
```

Dans le conteneur : `docker compose -f docker-compose.local.yml exec fastapi python -m pytest /fastApiProject/app/tests/<chemin> -v`.

## Attention : la suite efface la base de test

Au début de chaque session, `conftest.py` supprime entièrement la base MongoDB visée (fixture `vider_base_de_test`). Garde-fou : elle refuse de le faire si le nom de la base (variable `MONGO_DB`) ne se termine pas par `_test`. Ne jamais contourner ce contrôle. Les tests d'émission de factures ont besoin d'un replica set (transactions) ; `REQUIRE_TRANSACTIONS=1` fait échouer la suite si le replica set n'est pas prêt.

## Les trois couches (dossiers)

| Dossier | Ce qu'on y teste | Base réelle utilisée par le test ? |
|---|---|---|
| `unit_test/` | Une fonction, un service ou un CRUD isolé, avec des faux (fakes) | Non |
| `test_integration/` | Plusieurs briques ensemble sur une vraie base : concurrence, index uniques, contrôle d'accès, archivage | Oui |
| `test_endpoint/` | Routes HTTP via le client de test : droits par rôle, codes de réponse, format de la réponse | Oui |

MongoDB doit tourner dans tous les cas, même pour `unit_test/` : des fixtures de session (dans `conftest.py`) préparent la base de test avant le premier test.

## Convention de nommage

`test_<domaine>_<sujet>.py`, en français et au pluriel (`utilisateurs`, `groupes`, `sessions`, `organismes`, `factures`, `videos`, `modeles`, `comparaisons`…). Le dossier donne la couche, donc le nom ne la répète pas (sauf pour distinguer deux fichiers du même sujet : `…_service`, `…_endpoints`, `…_integration`). Les noms de tests décrivent la règle vérifiée, par exemple `test_formateurs_manquants_empechent_la_perte_silencieuse_d_eleves`.

## Qui fait quoi (par préfixe de fichier)

| Préfixe | Ce que ça couvre |
|---|---|
| `test_sessions_*` | Sessions et templates : création, clonage, droits (RBAC), visibilité, fin de session, allocation de modèles, cohérence avec l'organisme |
| `test_organismes_*` | Organismes : CRUD, assignation d'un admin, suppression (avec dépendances, factures), informations légales |
| `test_groupes_*`, `test_group_service_*` | Groupes : création, membres (validation des membres), nom unique, suppression, RBAC, filtres du formateur |
| `test_contrats_*` | Contrats de l'API : identifiants renvoyés en chaîne (jamais d'ObjectId), 400 ou 404 plutôt que 500 sur une entrée invalide, pour les groupes, sessions, authentification, import CSV, organismes |
| `test_utilisateurs_*` | Utilisateurs : endpoints, gestion enrichie, matricule, suppression (retrait des groupes), jeux de données de QA |
| `test_csv_*` | Import CSV : validation, formateurs (existence, organisme, rôle), doublons, liens d'activation, reprise après création du formateur, réimport sans retrait de membres |
| `test_factures_*` et `test_facturation_*` | Factures : modèle, calcul, HTML, PDF, service, émission (validation puis concurrence sur vraie base), endpoints ; facturation mensuelle depuis le registre de consommation |
| `test_consommation_*`, `test_budget_*`, `test_usage_*`, `test_reglages_*`, `test_videos_registre`, `test_videos_service_registre` | Registre de consommation, budget et plafonds par organisme, rapports d'usage, réglages (taux, marge, plafonds) |
| `test_droits_modeles_*`, `test_modeles_*`, `test_modele_*`, `test_models_config_*`, `test_factory_*`, `test_validate_model_*`, `test_preferences_*` | Quels modèles voit chaque utilisateur (résolveur, application, régression), configuration et amorçage des modèles, fabrique de modèles, modèle mal configuré, préférences d'organisme |
| `test_prompts_*`, `test_images_*`, `test_videos_*`, `test_video_service_*`, `test_comparaisons_*`, `test_erreur_fournisseur_*` | Générations et leur historique (y compris l'erreur renvoyée par le fournisseur) ; `…_controle_acces` = qui peut lire quoi |
| `test_auth_*`, `test_activation_*`, `test_finalisation_*`, `test_mots_de_passe_*`, `test_limitation_de_debit_*`, `test_rate_limit_*` | Connexion, activation par lien, finalisation d'inscription, mots de passe, limitation de débit (clé par utilisateur, drapeau `DISABLE_RATE_LIMIT`) |
| `test_comments_*`, `test_documentation_*`, `test_errors_*` | Commentaires, documentation de l'API, format des erreurs |
| `test_mail*`, `test_eden_*` | Envoi d'e-mails (simulé), client EdenAI (réessais, statut vidéo) |
| `test_audit_*` | Journal d'audit : une trace `[AUDIT]` par action sensible (groupes, comptes, modèles, préférences, factures, réglages) |
| `test_formateur_*` | Périmètre du formateur : gestion des utilisateurs, utilisateurs accessibles, indicateur « peut gérer » |
| `test_cors_*`, `test_index_*`, `test_compteurs_*`, `test_serialisation_*`, `test_*_caracterisation` | Origines et méthodes CORS ; index MongoDB créés au démarrage ; compteurs de numérotation ; identifiants renvoyés en chaîne ; tests de caractérisation (ils figent le comportement actuel avant un remaniement) |
| Petits utilitaires | `test_date_utils`, `test_calendar_utils`, `test_iban_utils`, `test_siren_utils`, `test_monnaie_utils`, `test_numerotation`, `test_infos_legales_model` |

## Fixtures partagées (`conftest.py`)

- `app/tests/conftest.py` : base de test, `client`, `tokens_de_connexion`, `mongo_access`, `suivi_documents` (nettoie ce que le test a créé), fichiers CSV types.
- `test_endpoint/conftest.py` : en-têtes par rôle (`entetes_superadmin`, `entetes_admin`, `formateur_headers`, `entetes_forme`), fabriques `fabrique_utilisateur_en_base`, `fabrique_groupe_en_base`, `fabrique_session_en_base`.
- `test_integration/conftest.py` : mêmes en-têtes, plus `db_organisme_factory`. La fausse clé EdenAI (`EDEN_API_KEY`) qui empêche tout appel réel est posée en tête du `conftest.py` racine, avant tout import.

L'envoi d'e-mails et les appels au fournisseur d'IA sont toujours simulés : aucun test n'envoie de vrai courrier ni ne consomme de crédits.

## Écrire ou modifier un test

1. Mettre le test dans le fichier de son domaine (voir le tableau), pas dans un nouveau fichier si un existant convient.
2. Choisir la couche la plus basse qui prouve la règle : unitaire avant intégration, intégration avant endpoint.
3. Un test = une règle, nommée par la règle. Éviter `pytest.skip` dans le corps d'un test : un test qui s'ignore tout seul masque une panne.
4. Tout test qui enchaîne des échecs de connexion doit viser une adresse inconnue ou un compte jetable (le délai après 5 échecs bloquerait les autres tests).
