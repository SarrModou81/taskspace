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

**Étape 3 (date limite : mercredi 2 décembre 2026) : vue d'ensemble et page d'une liste.** Cette étape est terminée.

| Tâche | Où |
| --- | --- |
| 3.1 Fonction d'accès commune (404 pour un non-membre) | `tasks/access.py` |
| 3.2 La tâche de l'URL appartient à la liste de l'URL | `get_task_for_member()` dans `tasks/access.py` |
| 3.3 Vue d'ensemble : mes listes et mes tâches | `dashboard()` dans `tasks/views.py`, `templates/tasks/dashboard.html` |
| 3.4 Page d'une liste : membres, tâches, avancement | `list_detail()`, `templates/tasks/list_detail.html` |
| 3.5 Blocs provisoires remplacés | `templates/tasks/*.html` (interface en français) |
| 3.6 États vides | `{% empty %}` dans les gabarits |
| 3.7 Requêtes optimisées | `select_related`, `annotate(Count(...))` dans `tasks/views.py` |
| 3.8 Tests d'accès | `tasks/test_views.py` (`AccessControlTests`) |

**Étape 4 (date limite : mercredi 9 décembre 2026) : formulaires, attribution, statuts.** Cette étape est terminée.

| Tâche | Où |
| --- | --- |
| 4.1 et 4.2 Créer ou modifier une liste (propriétaire seulement) | `list_create()`, `list_edit()`, `TaskListForm` dans `tasks/forms.py` |
| 4.3 Formulaire de tâche | `task_create()`, `task_edit()`, `TaskForm` |
| 4.4 Responsable limité aux membres, refus côté serveur | `TaskForm.__init__()` (queryset) + `Task.clean()` |
| 4.6 Marquer terminée ou rouvrir (POST) | `task_status()`, case à cocher dans `_task_row.html` |
| 4.7 Échéances dans le fuseau du projet | `DateTimeLocalInput` dans `tasks/forms.py` |
| 4.8 Formulaires Django, CSRF, contrôle d'accès dans chaque vue | `tasks/views.py` |
| 4.9 Styles des formulaires et des erreurs | `static/css/style.css` |

**Étape 5 (date limite : mercredi 16 décembre 2026) : membres, commentaires, suppression.** Cette étape est terminée.

| Tâche | Où |
| --- | --- |
| 5.1 et 5.2 Ajouter un membre par e-mail ou nom d'utilisateur, sans doublon | `member_add()`, `MemberAddForm` |
| 5.3 et 5.4 Retirer un membre : avertissement, tâches désattribuées, commentaires conservés | `member_remove()`, `member_confirm_remove.html` |
| 5.5 Page d'une tâche | `task_detail()`, `templates/tasks/task_detail.html` |
| 5.6 et 5.7 Commentaires (auteur membre, ordre chronologique, HTML échappé) | `comment_create()`, `CommentForm`, `Comment.clean()` |
| 5.8 Suppression d'une liste avec confirmation, en POST | `list_delete()`, `list_confirm_delete.html` |
| 5.9 Droits du propriétaire vérifiés côté serveur | `get_list_for_owner()` (403 pour un simple membre) |

**Étape 6 (date limite : mercredi 23 décembre 2026) : tests, sécurité, accessibilité.** Cette étape est terminée.

| Tâche | Où |
| --- | --- |
| 6.1 Tests complets | `tasks/test_views.py` (50 tests) |
| 6.2 CSRF et POST partout, aucune action destructrice en GET | `SecurityTests` |
| 6.3 Pagination des tâches et des commentaires | `_page()` dans `tasks/views.py`, `_pagination.html` |
| 6.4 Pas une requête par ligne | `QueryCountTests` |
| 6.5 Clavier et écran étroit | lien d'évitement, focus visible, vrais boutons, règles `@media` dans `style.css` |
| 6.6 Pas de secrets dans le dépôt | `.gitignore`, réglages HTTPS optionnels (`DJANGO_HTTPS`) |
| 6.9 Plus aucun bloc provisoire | `test_no_placeholder_left_in_pages` |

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

Les 97 tests vérifient les points suivants :

- **Accès :**
  - un visiteur est redirigé vers la connexion depuis toutes les pages ;
  - un non-membre reçoit une 404 sur toutes les pages et actions d'une liste, même en devinant les identifiants ;
  - un simple membre reçoit une 403 sur les actions réservées au propriétaire.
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
- **Pages et actions :**
  - vue d'ensemble, page d'une liste, avancement (y compris « 0 sur 0 ») et états vides ;
  - création et modification des listes et des tâches, et attribution refusée à une personne extérieure à la liste ;
  - changement de statut, ajout et retrait de membres, commentaires (y compris l'échappement du HTML) ;
  - suppression d'une liste après confirmation ;
  - pagination, nombre de requêtes constant, CSRF, refus des requêtes GET sur les actions.

## Choix techniques

- **Modèle utilisateur personnalisé (`accounts.User`).** C'est l'utilisateur Django standard, avec une seule différence : `email` est unique en base. Il est créé dès la première migration, car il est très difficile de changer de modèle utilisateur après coup. Les adresses sont enregistrées en minuscules.
- **`LoginRequiredMiddleware` (Django 5.1 et plus).** Toutes les pages demandent une connexion par défaut. Seules la connexion et l'inscription sont publiques. Une nouvelle vue est donc protégée sans rien ajouter.
- **Déconnexion en POST** : un formulaire avec jeton CSRF dans la barre du haut. Aucune action qui change l'état ne passe par un lien GET.
- **Fuseau horaire :** `Africa/Dakar` par défaut. On peut le changer avec `DJANGO_TIME_ZONE`.
- **Suppressions :** le propriétaire d'une liste, le créateur d'une tâche et l'auteur d'un commentaire sont protégés (`PROTECT`) pour garder l'historique ; on désactive un compte plutôt que de le supprimer. Supprimer le responsable d'une tâche la rend non attribuée (`SET_NULL`). Supprimer une liste efface ses tâches, commentaires et adhésions (`CASCADE`).
- **Règles vérifiées à deux niveaux :** en base de données (contraintes) et dans `clean()`, que les formulaires appellent automatiquement.
- **Contrôle d'accès centralisé (`tasks/access.py`) :** un non-membre reçoit une 404, pour ne même pas révéler qu'une liste existe. Un membre qui tente une action de propriétaire reçoit une 403.
- **Changements d'état en POST uniquement :** chaque action passe par un formulaire avec jeton CSRF. Les suppressions passent d'abord par une page de confirmation.
- **Interface en français :** les gabarits fournis, qui étaient en anglais, ont été traduits en les remplaçant par les vraies pages.

## Structure

```
config/          réglages, URL racine
accounts/        modèle User, inscription, URL de connexion / déconnexion
tasks/           modèles, accès (access.py), formulaires, vues, URL, admin, tests
templates/       base.html, 404.html, 403.html, tasks/*.html, registration/*.html
static/css/      style.css (+ styles des formulaires et des erreurs)
```
