from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Utilisateur Django standard, avec une adresse e-mail obligatoire et unique.

    Les mots de passe restent gérés par Django (empreinte dans `password`).
    """

    email = models.EmailField("adresse e-mail", unique=True)

    def save(self, *args, **kwargs):
        # Une seule forme en base : évite « Ali@x.sn » et « ali@x.sn » en double.
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)
