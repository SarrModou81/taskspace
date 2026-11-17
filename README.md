# Taskspace : listes de tâches collaboratives

Application Django réalisée à partir de la base pédagogique fournie. Le cahier des charges est dans [SPECIFICATION.md](SPECIFICATION.md).

## État d'avancement

**Étape 1 (date limite : mercredi 18 novembre 2026) : mise en place et authentification.** Cette étape est terminée.

| Tâche | Où |
| --- | --- |
| 1.1 Dépôt et `.gitignore` excluant `.env` et la base | `.gitignore` |
| 1.2 Projet Django et application `tasks` (plus `accounts` pour les comptes) | `config/`, `tasks/`, `accounts/` |
| 1.3 Gabarits et fichiers statiques | `config/settings.py` (`TEMPLATES`, `STATICFILES_DIRS`) |
| 1.4 Secrets lus dans l'environnement | `config/settings.py`, `.env.example` |
| 1.5 Fuseau horaire (`USE_TZ = True`, `TIME_ZONE`) | `config/settings.py` |
| 1.6 URL nommées `/`, `/lists/<id>/`, `/lists/<id>/tasks/<id>/` | `tasks/urls.py` (vues provisoires) |
| 1.7 Authentification Django | `accounts/models.py` (`AbstractUser`) |
| 1.8 Pages de connexion et d'inscription | `templates/registration/` |
| 1.9 Adresse e-mail unique | `accounts/models.py`, `accounts/forms.py` |
| 1.10 Visiteur redirigé vers la connexion | `LoginRequiredMiddleware` dans `config/settings.py` |

**Étape 2 (date limite : mercredi 25 novembre 2026) : modèles de données.** Cette étape est terminée.

| Tâche | Où |
| --- | --- |
| 2.1 à 2.5 `TaskList`, `Membership`, `Task`, `Comment`, avec les trois statuts | `tasks/models.py` |
| 2.6 `on_delete` défini pour chaque clé étrangère | `tasks/models.py` (tableau en tête du fichier) |
| 2.7 Propriétaire inscrit automatiquement comme membre | `TaskList.save()` |
| 2.8 `completed_at` rempli ou effacé selon le statut | `Task.save()` |
| 2.9 Migrations, admin, données de démonstration | `tasks/migrations/`, `tasks/admin.py`, `python manage.py seed_demo` |
| 2.10 Tests des modèles et des suppressions | `tasks/test_models.py` |

## Installation

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # Windows : copy .env.example .env
# Puis mettez une vraie clé dans DJANGO_SECRET_KEY :
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

python manage.py migrate
python manage.py seed_demo         # facultatif : comptes awa, moussa, fatou (mot de passe Demo-Taskspace-2026)
python manage.py createsuperuser   # facultatif, pour l'admin
python manage.py runserver
```

Ouvrez ensuite http://127.0.0.1:8000/. Vous êtes redirigé vers la page de connexion : créez un compte avec le lien « Créer un compte ».

## Tests

```bash
python manage.py test
```

Les 47 tests vérifient les points suivants :

- **Accès :** un visiteur est redirigé vers la connexion depuis chacune des 3 pages ; les URL nommées sont correctes.
- **Inscription :**
  - l'adresse e-mail est obligatoire et unique, sans tenir compte des majuscules ;
  - la protection CSRF est active ;
  - seule l'empreinte du mot de passe est stockée.
- **Connexion :** les erreurs s'affichent clairement et le paramètre `next` est respecté.
- **Déconnexion :** elle n'est possible qu'en POST.
- **Modèles :**
  - le propriétaire devient membre automatiquement, et un même membre ne peut pas être ajouté deux fois ;
  - seuls les trois statuts sont acceptés, et `completed_at` suit le statut de la tâche ;
  - le responsable et l'auteur d'un commentaire doivent être membres de la liste ;
  - le titre, le nom de la liste et le texte d'un commentaire ne peuvent pas être vides ;
  - chaque suppression a le comportement prévu.

## Choix techniques

- **Modèle utilisateur personnalisé (`accounts.User`).** C'est l'utilisateur Django standard, avec une seule différence : `email` est unique en base. Il est créé dès la première migration, car il est très difficile de changer de modèle utilisateur après coup. Les adresses sont enregistrées en minuscules.
- **`LoginRequiredMiddleware` (Django 5.1 et plus).** Toutes les pages demandent une connexion par défaut. Seules la connexion et l'inscription sont publiques. Une nouvelle vue est donc protégée sans rien ajouter.
- **Déconnexion en POST** : un formulaire avec jeton CSRF dans la barre du haut. Aucune action qui change l'état ne passe par un lien GET.
- **Fuseau horaire :** `Africa/Dakar` par défaut. On peut le changer avec `DJANGO_TIME_ZONE`.
- **Suppressions :** le propriétaire d'une liste, le créateur d'une tâche et l'auteur d'un commentaire sont protégés (`PROTECT`) pour garder l'historique ; on désactive un compte plutôt que de le supprimer. Supprimer le responsable d'une tâche la rend non attribuée (`SET_NULL`). Supprimer une liste efface ses tâches, commentaires et adhésions (`CASCADE`).
- **Règles vérifiées à deux niveaux :** en base de données (contraintes) et dans `clean()`, que les formulaires de l'étape 4 appelleront automatiquement.
- **Vues de `tasks/` provisoires :** elles affichent les gabarits fournis. Les données réelles et le contrôle d'appartenance à une liste arrivent aux étapes 2 et 3.

## Structure

```
config/          réglages, URL racine
accounts/        modèle User, inscription, URL de connexion / déconnexion
tasks/           vues et URL de l'application (provisoires à l'étape 1)
templates/       base.html, tasks/*.html, registration/*.html
static/css/      style.css (+ styles des formulaires et des erreurs)
```
