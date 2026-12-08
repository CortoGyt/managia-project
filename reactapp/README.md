![AI EXPLORER](/reactapp/public/aiexplorerwhite.png)

# AI Explorer - Application Next.js

Le front de la plateforme : l'interface des formateurs, des administrateurs et des formés. Le projet général est présenté dans le [README racine](../README.md).

Technologies : [`Next.js`](https://nextjs.org) 16 (App Router), [`React`](https://react.dev) 19, TypeScript, [`Tailwind CSS`](https://tailwindcss.com), [`shadcn/ui`](https://ui.shadcn.com), `react-hook-form` avec [`zod`](https://zod.dev) pour les formulaires.

## Les pages

Les pages sont dans `src/app/(dashboard)/(routes)/` (connexion et inscription dans `src/app/(auth)/`).

| Page | Rôle |
|---|---|
| `/dashboard` | Accueil : les outils disponibles. |
| `/conversation`, `/imagegenerator`, `/videogenerator` | Génération de texte, d'images et de vidéos. |
| `/sessions`, `/groups`, `/users`, `/organizations` | Gestion des sessions (et de leurs templates), des groupes, des utilisateurs (dont l'import CSV) et des organismes. |
| `/models`, `/usage`, `/budgets` | Modèles d'IA autorisés, consommation et budget mensuel. |
| `/facturation` | Factures et avoirs : émission par le SuperAdmin, consultation par l'Admin de l'organisme client. |
| `/sauvegardes` | État et historique des sauvegardes de la base (SuperAdmin). |
| `/documentations`, `/support` | Liens de documentation, commentaires des utilisateurs. |

Les rôles autorisés pour chaque page sont définis dans `lib/roles` (`ROLES_PAR_PAGE`) : la barre latérale et les gardes de page s'en servent. L'API refuse de toute façon une action non autorisée.

## Organisation

| Dossier | Contenu |
|---|---|
| `src/app/` | Les pages et les mises en page. |
| `components/` | Les composants, rangés par fonctionnalité ; `components/ui/` contient les composants génériques de shadcn/ui (à ne pas modifier à la main). |
| `hooks/`, `services/`, `lib/` | Hooks (dont `useAuthFetch`, qui appelle l'API), accès aux données, utilitaires et droits. |
| `schema/` | Schémas `zod` des formulaires. |
| `types/` et `types.ts` | Types TypeScript. |

Les appels à l'API passent par `useAuthFetch` : le jeton de session est un cookie `HttpOnly`, que le navigateur envoie tout seul.

## Démarrage

Le plus simple est de lancer toute l'application avec Docker (voir le [README racine](../README.md)). Le conteneur du front écoute sur `http://localhost:3000`. Après un changement de dépendances, reconstruire le conteneur :

```bash
docker compose -f docker-compose.local.yml -f docker-compose.dev.yml up -d --build -V reactapp
```

Hors Docker, depuis `reactapp/` : `npm install`, puis `npm run dev`. L'adresse de l'API se règle avec la variable `NEXT_PUBLIC_API_BASE_URL` (en local : `http://localhost:8002/api`, comme dans `docker-compose.local.yml`).

## Commandes

| Commande | Effet |
|---|---|
| `npm run dev` | Serveur de développement. |
| `npm run build` | Compilation de production. |
| `npm run lint` | ESLint. |
| `npm test` | Tests (Vitest, Testing Library, jsdom), fichiers `*.test.ts` et `*.test.tsx` à côté du code testé. |
| `npx tsc --noEmit` | Vérification des types. |
| `npx knip` | Recherche de fichiers, d'exports et de dépendances inutilisés. |

Avant de commiter un changement du front, lancer `npm test`, `npx tsc --noEmit`, `npm run lint` et `npm run build` : la CI exécute les quatre, et un échec bloque le déploiement.

Les tests rendent les composants dans jsdom, sans navigateur ni réseau. Un composant qui appelle l'API se teste en remplaçant `useAuthFetch` par une fausse fonction (`vi.mock`) : voir `components/settings/dashboard/user_import_csv.test.tsx`.

## Conventions

Les noms de fonctions sont en français (camelCase sans accents, verbe à l'infinitif en tête : `recupererOrganismes`, `gererSuppression`), comme tous les textes de l'interface, avec vouvoiement. Les noms de composants, de fichiers et de propriétés de contextes restent en anglais. Les règles complètes sont dans le [README racine](../README.md).
