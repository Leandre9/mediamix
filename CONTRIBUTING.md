# Contribuer à MediaMix

Ce document explique comment proposer une modification au projet.

## Déroulé d'une contribution

1. **Issue** : toute modification part d'une issue qui décrit l'objectif, les tâches et les critères d'acceptation.
2. **Branche** : on crée une branche depuis `main` à jour (voir « Stratégie de branches »).
3. **Commits** : on commite en suivant Conventional Commits (voir plus bas).
4. **Pull request** : on ouvre une PR vers `main`, avec `Closes #<numéro>` dans la description pour lier l'issue.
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

Refs #<numéro de l'issue>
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

## Pull requests

- Une PR traite **une seule issue**.
- Le titre suit la même convention que les commits.
- La description indique : le contexte (`Closes #…`), ce qui change, comment tester, et les points à relire.
- Avant de demander une review : les tests passent en local et le lint est propre.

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
