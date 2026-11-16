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

## Installation

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # Windows : copy .env.example .env
# Puis mettez une vraie clé dans DJANGO_SECRET_KEY :
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

python manage.py migrate
python manage.py createsuperuser   # facultatif, pour l'admin
python manage.py runserver
```

Ouvrez ensuite http://127.0.0.1:8000/. Vous êtes redirigé vers la page de connexion : créez un compte avec le lien « Créer un compte ».

## Tests

```bash
python manage.py test
```

Les 19 tests vérifient les points suivants :

- **Accès :** un visiteur est redirigé vers la connexion depuis chacune des 3 pages ; les URL nommées sont correctes.
- **Inscription :**
  - l'adresse e-mail est obligatoire et unique, sans tenir compte des majuscules ;
  - la protection CSRF est active ;
  - seule l'empreinte du mot de passe est stockée.
- **Connexion :** les erreurs s'affichent clairement et le paramètre `next` est respecté.
- **Déconnexion :** elle n'est possible qu'en POST.

## Choix techniques

- **Modèle utilisateur personnalisé (`accounts.User`).** C'est l'utilisateur Django standard, avec une seule différence : `email` est unique en base. Il est créé dès la première migration, car il est très difficile de changer de modèle utilisateur après coup. Les adresses sont enregistrées en minuscules.
- **`LoginRequiredMiddleware` (Django 5.1 et plus).** Toutes les pages demandent une connexion par défaut. Seules la connexion et l'inscription sont publiques. Une nouvelle vue est donc protégée sans rien ajouter.
- **Déconnexion en POST** : un formulaire avec jeton CSRF dans la barre du haut. Aucune action qui change l'état ne passe par un lien GET.
- **Fuseau horaire :** `Africa/Dakar` par défaut. On peut le changer avec `DJANGO_TIME_ZONE`.
- **Vues de `tasks/` provisoires :** elles affichent les gabarits fournis. Les données réelles et le contrôle d'appartenance à une liste arrivent aux étapes 2 et 3.

## Structure

```
config/          réglages, URL racine
accounts/        modèle User, inscription, URL de connexion / déconnexion
tasks/           vues et URL de l'application (provisoires à l'étape 1)
templates/       base.html, tasks/*.html, registration/*.html
static/css/      style.css (+ styles des formulaires et des erreurs)
```
