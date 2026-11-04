from django.contrib.auth.base_user import BaseUserManager


class UtilisateurManager(BaseUserManager):
    use_in_migrations = True

    def _creer(self, email, numero_piece, password, **extra):
        if not email:
            raise ValueError("L'adresse e-mail est obligatoire.")
        if not numero_piece:
            raise ValueError("Le numéro de pièce est obligatoire.")
        utilisateur = self.model(
            email=self.normalize_email(email),
            numero_piece=numero_piece,
            **extra,
        )
        utilisateur.set_password(password)
        utilisateur.save(using=self._db)
        return utilisateur

    def create_user(self, email, numero_piece, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._creer(email, numero_piece, password, **extra)

    def create_superuser(self, email, numero_piece, password=None, **extra):
        extra.setdefault("role", "ADMIN")
        extra["is_staff"] = True
        extra["is_superuser"] = True
        return self._creer(email, numero_piece, password, **extra)