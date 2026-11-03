# Contribuer à AI-Education-Suite

## Qualité du code et sécurité

### Hooks pre-commit

Tous les commits passent par les hooks `pre-commit`, qui détectent les secrets, les problèmes de formatage et les erreurs YAML **avant** qu'ils n'atteignent le dépôt.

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
   - Committez la modification de la baseline avec le message suivant :
     ```
     [security] update baseline: false positive in {file}
     reason: {why not a secret, e.g., "test JWT mock"}
     ```
   - Ajoutez une explication dans la description de la PR.
   - **Une revue et une approbation sont requises avant la fusion** (pas d'auto-fusion).

### Politique de revue de la baseline

- Toute modification de `.secrets.baseline` doit faire l'objet d'une PR justifiée.
- Gardez des diffs réduits et incluez la justification dans le message de commit.
- Indiquez le lien vers l'incident ou le ticket lorsqu'un vrai secret est renouvelé.
- Les relecteurs doivent approuver avant la fusion (cela évite les fuites de secrets via la baseline).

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

1. **L'étape pre-commit** s'exécute en premier (détection des secrets, formatage du code, validation YAML).
2. **Les tests** s'exécutent une fois pre-commit réussi.
3. Le build échoue si l'une de ces étapes échoue.

Un second job, Front, vérifie les types, le lint et la construction du front.

## Documentation

- Mettez à jour [PRECOMMIT-SECRETS-README.md](PRECOMMIT-SECRETS-README.md) lors de l'ajout de nouvelles règles de détection de secrets.
- Mettez à jour ce fichier lors d'une modification de la politique de baseline ou de l'ajout de nouveaux contrôles.

## Des questions ?

Consultez :
- Configuration des secrets : [PRECOMMIT-SECRETS-README.md](PRECOMMIT-SECRETS-README.md)
- Tests : [fastApiProject/README.md](../fastApiProject/README.md)
- Architecture : [README.md](../README.md)
