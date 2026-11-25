PRECOMMIT & BASELINE DES SECRETS — Installation et maintenance
==============================================================

Objectif
--------
- Rendre la baseline `pre-commit` + `detect-secrets` fiable sur les postes de développement et en CI.
- Prévenir les fuites accidentelles de secrets, garder la CI verte, gérer les faux positifs.

Configuration du projet (AI-Education-Suite)
--------------------------------------------
**Backend:** FastAPI (Python 3.11 en CI ; utiliser 3.10.19 localement si nécessaire)
**Frontend:** React/Next.js (Node.js, ESLint/TypeScript)
**CI:** GitHub Actions (`.github/workflows/ci.yml` et autres)
**Analyse des secrets:** `detect-secrets` v1.5.0 avec `.secrets.baseline`
**Lint Python:** `ruff` v0.16.6 (hook `ruff-check` de `.pre-commit-config.yaml`, version épinglée : même résultat en local et en CI)
**Environnements:**
  - Dev : venv `.mangiavenv`
  - Dépendances dev : `fastApiProject/requirements-dev.txt`
  - Dépendances prod : `fastApiProject/requirements.txt`
  - Node : devDeps de `package.json`

État actuel
-----------
✅ `.pre-commit-config.yaml` configuré avec detect-secrets v1.5.0
✅ `.secrets.baseline` initialisée avec 27 détecteurs (AWS, Azure, tokens GitHub, JWT, clés cryptographiques, etc.)
✅ Les jobs GitHub Actions de CI existent
✅ Le job Back de `.github/workflows/ci.yml` installe pre-commit puis lance `pre-commit run --all-files`, avant les tests

Étapes de configuration explicites
----------------------------------

### Phase 1 : Valider l'environnement local
1. **Installer pre-commit** dans le venv actif :
   ```bash
   source .mangiavenv/bin/activate
   pip install pre-commit==4.1.0
   ```

2. **Installer les hooks git** (exécutés lors de `git commit`) :
   ```bash
   pre-commit install
   ```

3. **Tester les hooks sur tous les fichiers** (première exécution de référence) :
   ```bash
   pre-commit run --all-files
   ```

4. **Examiner la sortie de la première exécution :**
   - Si detect-secrets signale des fichiers : examiner chacun d'eux (voir la Phase 2 ci-dessous).
   - Si trailing-whitespace/end-of-file-fixer échoue : les corrections sont appliquées automatiquement à la prochaine exécution.
   - Si check-yaml échoue : corriger la syntaxe YAML des fichiers signalés.
   - Si ruff signale des alertes : corriger le code ; `python3 -m ruff check fastApiProject --fix` applique les corrections sûres (imports triés, `noqa` inutiles).

### Phase 2 : Gérer la baseline (approuver uniquement les faux positifs)
Lorsque detect-secrets signale une chaîne de caractères :

**Si c'est un secret réel :**
1. Identifier la source (d'où provient le secret).
2. Renouveler immédiatement l'identifiant (invalider l'ancien token/la clé).
3. Supprimer le secret signalé du code/de la configuration (ne pas le committer).
4. Créer une issue GitHub : `[Security] Secret rotation: {service}` avec le lien vers le ticket.
5. Relancer `pre-commit run --all-files` pour vérifier que tout est propre.

**Si c'est un faux positif** (par exemple, valeur de mock de test, placeholder) :
1. **Vérifier le faux positif localement :**
   ```bash
   detect-secrets scan --baseline .secrets.baseline | grep {file-path}
   ```
2. **Ajouter à la baseline** (avec la justification) :
   ```bash
   detect-secrets scan --update .secrets.baseline --all-files
   ```
3. **Committer la mise à jour de la baseline** avec un message d'une ligne, en français :
   ```
   Met à jour la baseline des secrets : faux positif dans {fichier}
   ```
   La raison (par exemple « valeur de JWT de test, pas un vrai jeton ») et le numéro de ticket éventuel vont dans la
   description de la PR.
4. **Pousser vers la PR** avec une explication dans la description. Exiger une revue et une approbation avant la fusion.

### Phase 3 : Intégration dans la CI (déjà en place)
Les deux étapes suivantes existent déjà dans **`.github/workflows/ci.yml`** (job Back, Python 3.11) :
```yaml
- name: Install pre-commit
  run: pip install pre-commit==4.1.0

- name: Run pre-commit (detect-secrets, formatting)
  run: pre-commit run --all-files
```

### Phase 4 : Politique de baseline
Cette politique est déjà décrite dans `CONTRIBUTING.md` :
- Les modifications de la baseline nécessitent une PR et une approbation (pas de push direct).
- Petites modifications de la baseline uniquement ; inclure la justification dans la description de la PR.
- Ne pas régénérer la baseline depuis zéro (`detect-secrets scan --all-files > .secrets.baseline`) sans raison : cela
  l'écrase. Préférer `--update`. La régénération complète est un dernier recours, à faire relire.
- En cas de renouvellement d'un secret : mettre à jour la baseline et référencer le ticket dans la PR.

### Phase 5 : Maintenance (mensuelle)
- Vérifier les mises à jour : `pip install --upgrade pre-commit detect-secrets`
- Tester les mises à jour d'abord dans une branche de fonctionnalité.
- Exécuter `pre-commit run --all-files` après la mise à jour, et committer si la baseline change.

Dépannage
---------

| Problème | Solution |
|---------|----------|
| ruff passe en local mais échoue en CI sur `EXE001` ou `EXE002` | Sous WSL, ruff ne contrôle pas les droits d'exécution des fichiers. Un fichier sans `#!` ne doit pas être exécutable (`git update-index --chmod=-x <fichier>`) ; un script avec `#!` doit l'être (`--chmod=+x`). |
| Le hook local passe, la CI échoue | Incompatibilité de version Python (3.10 vs 3.11). Utiliser 3.11 dans le venv : la CI et la production sont en 3.11. |
| detect-secrets signale `error: reading baseline` | Dernier recours : supprimer `.secrets.baseline`, le régénérer avec `detect-secrets scan > .secrets.baseline`, puis refaire la baseline et la faire relire. |
| Hook trop lent en CI | Ajouter un cache pour pip/pre-commit, ou exécuter uniquement sur les PR (pas à chaque commit). |
| Un faux positif apparaît 10 fois | Vérifier si la génération de la baseline est défaillante ; la régénérer. |
| Conflits de fusion dans `.secrets.baseline` | Ne pas éditer manuellement. Régénérer la baseline sur `dev`, puis refaire la baseline de la branche de fonctionnalité. |

Notes de sécurité
-----------------
- **Ne jamais supprimer `.secrets.baseline` aveuglément.** Toujours la régénérer avec `detect-secrets scan`.
- **Examiner chaque modification de la baseline.** Des approbations sont requises pour éviter les fuites de secrets via la baseline.
- **Renouveler immédiatement en cas de secret réel.** Ne pas committer de secrets, même temporairement.

Référence des commandes
-----------------------
```bash
# Installer et activer
source .mangiavenv/bin/activate
pip install pre-commit==4.1.0
pre-commit install

# Test (tous les fichiers)
pre-commit run --all-files

# Test (fichiers indexés uniquement)
pre-commit run

# Mettre à jour la baseline
detect-secrets scan --update .secrets.baseline --all-files

# Afficher la configuration de la baseline
cat .secrets.baseline | head -100

# Régénérer la baseline depuis zéro (dernier recours, à faire relire !)
detect-secrets scan --all-files > .secrets.baseline
```

Contenu de la baseline (27 détecteurs)
--------------------------------------
Détecteurs actuellement activés dans `.secrets.baseline` :
- AWS (AccessKey, SecretKey)
- Azure (clés de stockage)
- Tokens GitHub
- Tokens GitLab
- Basic Auth (HTTP)
- Tokens JWT
- Clés API OpenAI
- Clés privées (PEM, RSA)
- Tokens Slack, Twilio, Stripe
- Entropie élevée (Base64 et hexadécimal), mots-clés (`KeywordDetector`), adresses IP publiques
- Autres services : Artifactory, Cloudant, Discord, IBM Cloud (2), Mailchimp, npm, PyPI, SendGrid, Softlayer, Square, Telegram

**Aucune exception** n'est actuellement configurée pour les détecteurs. Si le taux de faux positifs est trop élevé, ajuster uniquement `.pre-commit-config.yaml` après validation par l'équipe.

Journal des modifications
-------------------------
- v1 (2026-06-09) : Reconstruit avec le contexte du projet (FastAPI + React, CI Python 3.11, detect-secrets v1.5.0, GitHub Actions)
  - Ajout de la configuration locale (Phase 1)
  - Ajout de la gestion de la baseline (Phase 2)
  - Ajout du modèle d'intégration CI (Phase 3)
  - Ajout d'une matrice de dépannage
  - Signalement de l'étape CI manquante (pre-commit pas encore imposé dans les workflows)
- 2026-11-03 : traduction en français ; état de la CI mis à jour (l'étape pre-commit existe déjà) ; renvoi vers un fichier inexistant retiré
- 2026-11-25 : message de commit de la baseline aligné sur `CONTRIBUTING.md` (une ligne, en français) ; branche `dev` à la place de `main` ; régénération complète de la baseline présentée comme un dernier recours ; conseil de passer la CI en 3.10 retiré
