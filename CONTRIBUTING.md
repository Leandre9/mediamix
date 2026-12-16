# Contribuer à MediaMix

Ce document explique comment proposer une modification au projet.

## Où se trouve quoi

- **Code, branches, pull requests et merges** : [`Leandre9/mediamix`](https://github.com/Leandre9/mediamix). C'est le dépôt `origin` ; on n'y pousse plus rien d'autre.
- **Issues, milestones et tableau de suivi** : [`EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25`](https://github.com/EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25/issues). On n'y pousse plus de code.

Comme les issues sont dans un autre dépôt, on les référence toujours sous leur forme complète : `EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25#<numéro>`. GitHub lie alors la PR à l'issue et ferme l'issue au merge sur `main`.

## Déroulé d'une contribution

1. **Issue** : toute modification part d'une issue, créée sur le dépôt de suivi, qui décrit l'objectif, les tâches et les critères d'acceptation.
2. **Branche** : on crée une branche depuis `main` à jour (voir « Stratégie de branches »).
3. **Commits** : on commite en suivant Conventional Commits (voir plus bas).
4. **Pull request** : on ouvre une PR vers `main`, avec `Closes EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25#<numéro>` dans la description pour lier l'issue.
5. **Review** : au moins un autre membre de l'équipe relit et approuve. La CI doit passer.
6. **Merge** : l'auteur de la PR merge, puis supprime la branche.

## Stratégie de branches

- `main` est **protégée** : on n'y pousse jamais directement, tout passe par une PR relue.
- Chaque modification se fait sur une branche courte, créée depuis `main` :

| Préfixe | Usage | Exemple |
|---|---|---|
| `feat/` | nouvelle fonctionnalité | `feat/library-scan` |
| `fix/` | correction de bug | `fix/subtitle-encoding` |
| `docs/` | documentation, ADR | `docs/adr-002-playback` |
| `chore/` | configuration, dépendances, outillage | `chore/project-structure` |
| `test/` | ajout ou correction de tests | `test/api-pairing` |
| `refactor/` | réorganisation du code sans changer le comportement | `refactor/player-interface` |

Les noms de branches sont en anglais, en minuscules, avec des tirets.

## Convention de commits

Nous suivons [Conventional Commits](https://www.conventionalcommits.org/fr/v1.0.0/). Les messages sont en anglais.

```
<type>(<portée optionnelle>): <description courte à l'impératif>

<corps optionnel : le pourquoi du changement>

Refs EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25#<numéro de l'issue>
```

| Type | Usage |
|---|---|
| `feat` | nouvelle fonctionnalité |
| `fix` | correction de bug |
| `docs` | documentation uniquement |
| `test` | tests uniquement |
| `refactor` | changement de code sans nouvelle fonctionnalité ni correction |
| `chore` | configuration, dépendances, outillage |
| `ci` | configuration de la CI |

Exemples :

```
feat(library): add incremental scan of local sources
fix(player): resume playback at saved position
docs: add ADR 002 on playback engine choice
```

Un changement qui casse la compatibilité se signale par un `!` après le type (`feat(api)!: ...`) et une ligne `BREAKING CHANGE:` dans le corps.

## Style de code

Le style est appliqué automatiquement. Les outils sont ceux de l'[ADR 001](docs/adr/001-stack.md) :

| Partie | Lint | Formatage | Types | Config |
|---|---|---|---|---|
| Media center (`app/`) | Ruff | Ruff | mypy (`strict`) | `app/pyproject.toml` |
| Télécommande (`remote/`) | ESLint | Prettier | TypeScript (`tsc`) | `remote/eslint.config.mjs`, `remote/.prettierrc` |

### Hook pre-commit

À installer une fois après le clonage, depuis la racine du dépôt :

```bash
uv tool install pre-commit
pre-commit install
```

À chaque `git commit`, les hooks vérifient les fichiers commités :

- les hooks qui savent corriger (format, imports, espaces, fin de fichier) **modifient les fichiers et bloquent le commit**. Il suffit de relire les corrections, de refaire `git add`, puis de recommiter ;
- les erreurs qui demandent une correction à la main (mypy, certaines règles ESLint) **bloquent le commit** jusqu'à ce qu'elles soient corrigées.

Pour lancer tous les hooks sur tout le dépôt :

```bash
pre-commit run --all-files
```

On ne contourne pas les hooks avec `git commit --no-verify` : la CI lance les mêmes vérifications et bloquera la PR.

### Commandes manuelles

Media center, depuis `app/` :

```bash
uv run ruff check .          # lint
uv run ruff check --fix .    # lint avec corrections automatiques
uv run ruff format .         # formatage
uv run mypy src              # vérification des types
uv run pytest                # tests
```

Télécommande, depuis `remote/` :

```bash
pnpm lint                    # lint
pnpm format                  # formatage
pnpm format:check            # vérification du formatage sans modifier
pnpm test                    # tests
pnpm build                   # compilation TypeScript et build Vite
```

### Intégration continue

La CI (`.github/workflows/ci.yml`) lance sur chaque PR vers `main` le lint, la vérification du formatage, mypy, les tests et le build des deux parties. Une PR ne peut pas être mergée si la CI échoue.

## Pull requests

- Une PR traite **une seule issue**.
- Le titre suit la même convention que les commits.
- La description indique : le contexte (`Closes EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25#…`), ce qui change, comment tester, et les points à relire.
- Avant de demander une review : `pre-commit run --all-files` passe et les tests passent en local (voir « Style de code »).

## Versionnage

Nous suivons le [versionnage sémantique](https://semver.org/lang/fr/) : `MAJEUR.MINEUR.CORRECTIF`.

- `MAJEUR` : changement incompatible (API de contrôle, format des extensions…) ;
- `MINEUR` : nouvelle fonctionnalité compatible ;
- `CORRECTIF` : correction de bug.

Tant que le produit n'est pas terminé, la version reste en `0.x.y`.

Un tag est posé sur `main` à chaque étape clé :

| Étape | Tag |
|---|---|
| Suivi 1 | `v0.1.0` |
| Suivi 2 (médiathèque et lecture démontrables) | `v0.2.0` |
| Suivis suivants | `v0.3.0`, `v0.4.0`… |
| Rendu final | `v1.0.0` |

```bash
git switch main && git pull
git tag -a v0.2.0 -m "Suivi 2: library and playback"
git push origin v0.2.0
```
