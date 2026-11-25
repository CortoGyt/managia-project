# Contribuer à AI-Education-Suite

## Qualité du code et sécurité

### Hooks pre-commit

Tous les commits passent par les hooks `pre-commit`, qui détectent les secrets, les problèmes de formatage, les erreurs YAML et les erreurs de style Python (`ruff`) **avant** qu'ils n'atteignent le dépôt.

**Installation en local :**
```bash
source .mangiavenv/bin/activate
pip install pre-commit==4.1.0
pre-commit install
pre-commit run --all-files  # tester tous les fichiers une fois
```

Une fois l'installation terminée, les hooks s'exécutent automatiquement lors d'un `git commit`.

### Secrets et `.secrets.baseline`

Nous utilisons `detect-secrets` pour prévenir les fuites accidentelles d'identifiants.

**Si detect-secrets signale votre code lors d'un commit :**

1. **S'agit-il d'un vrai secret ?** (clé API, token, mot de passe)
   - Renouvelez immédiatement l'identifiant (marquez-le comme invalide).
   - Supprimez le secret de votre code.
   - Créez une issue GitHub : `[Security] Secret rotation: {service}`.
   - Committez le code nettoyé ; la CI passera.

2. **S'agit-il d'un faux positif ?** (valeur de mock de test, chaîne d'exemple, placeholder)
   - Documentez pourquoi cette valeur est sans danger (fixture de test, mock, pas un vrai token).
   - Exécutez : `detect-secrets scan --update .secrets.baseline --all-files`
   - Committez la modification de la baseline avec un message d'une ligne, par exemple :
     ```
     Met à jour la baseline des secrets : faux positif dans {fichier}
     ```
   - Expliquez dans la description de la PR pourquoi ce n'est pas un secret (par exemple « faux JWT de test »).
   - **Une revue et une approbation sont requises avant la fusion** (pas d'auto-fusion).

### Politique de revue de la baseline

- Toute modification de `.secrets.baseline` doit faire l'objet d'une PR justifiée.
- Gardez des diffs réduits et incluez la justification dans la description de la PR.
- Indiquez le lien vers l'incident ou le ticket lorsqu'un vrai secret est renouvelé.
- Les relecteurs doivent approuver avant la fusion (cela évite les fuites de secrets via la baseline).

## Messages de commit

- Une seule ligne, claire, en français, qui dit ce que fait le commit (par exemple « Retire l'image fastapi.jpg inutilisée »).
- Pas de préfixe générique (« Fix: », « Update: »…) et pas de corps de message : le détail va dans la description de la PR.

## Branches et déploiement

- `dev` : branche de développement ; la CI s'exécute à chaque push.
- `prod` : branche de production. Le workflow `deployment_prod.yml` déploie sur le serveur à chaque push sur `prod`.
- Déployer : `git push origin dev:prod`, une fois la CI de `dev` verte.
- Sur le serveur, lancer `docker builder prune -f` **avant** et **après** chaque déploiement (voir [MAINTENANCE-PROCEDURES.md](MAINTENANCE-PROCEDURES.md)), puis contrôler que les conteneurs sont `Up` et que `/api/health` répond 200.

## Tests

### Exécuter les tests en local

```bash
cd fastApiProject
pytest app/tests
```

### Exécuter la vérification pre-commit complète

```bash
pre-commit run --all-files
```

La CI exécute pre-commit et pytest à chaque push.

## Workflow CI/CD

1. **L'étape pre-commit** s'exécute en premier (détection des secrets, formatage du code, validation YAML, `ruff`).
2. **Les tests** s'exécutent une fois pre-commit réussi.
3. Le build échoue si l'une de ces étapes échoue.

Un second job, Front, vérifie les types, le lint et la construction du front.

## Documentation

- Mettez à jour [PRECOMMIT-SECRETS-README.md](PRECOMMIT-SECRETS-README.md) lors de l'ajout de nouvelles règles de détection de secrets.
- Mettez à jour ce fichier lors d'une modification de la politique de baseline ou de l'ajout de nouveaux contrôles.

## Des questions ?

Consultez :
- Configuration des secrets : [PRECOMMIT-SECRETS-README.md](PRECOMMIT-SECRETS-README.md)
- Tests : [fastApiProject/app/tests/README.md](../fastApiProject/app/tests/README.md)
- Architecture et conventions de code : [README.md](../README.md)
