class SourceReadOnlyRouter:
    """Empêche Django d'écrire ou de créer des tables sur la base source."""

    def db_for_write(self, model, **hints):
        return "default"

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        return db != "source"