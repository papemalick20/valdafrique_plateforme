from apps.accounts.permissions import LectureMixin


class GrilleMixin(LectureMixin):
    """Liste en grille : taille de page au choix, tri par colonne, pagination."""

    tailles = (10, 25, 50, 100)
    taille_par_defaut = 10
    tris = {}                                   # clé de colonne -> champs de tri
    tri_par_defaut = ("nom", "prenom")

    def get_paginate_by(self, queryset):
        try:
            taille = int(self.request.GET.get("taille", self.taille_par_defaut))
        except (TypeError, ValueError):
            return self.taille_par_defaut
        return taille if taille in self.tailles else self.taille_par_defaut

    def ordonner(self, queryset):
        demande = self.request.GET.get("tri", "")
        champs = self.tris.get(demande.lstrip("-"))
        if not champs:                          # tri inconnu : on l'ignore
            return queryset.order_by(*self.tri_par_defaut)
        if demande.startswith("-"):
            champs = ["-" + champ for champ in champs]
        return queryset.order_by(*champs, "pk")

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        page = contexte.get("page_obj")
        if page is not None:
            paginator = page.paginator
            contexte["pages"] = [
                {"numero": numero, "ellipse": numero == paginator.ELLIPSIS}
                for numero in paginator.get_elided_page_range(
                    page.number, on_each_side=1, on_ends=1
                )
            ]
        contexte["tailles"] = self.tailles
        contexte["taille"] = self.get_paginate_by(None)
        return contexte