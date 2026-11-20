from django import forms

from .models import ContratJournalier


class PointageForm(forms.ModelForm):
    class Meta:
        model = ContratJournalier
        fields = ["nb_jours_effectues", "nb_heures_sup"]
        labels = {
            "nb_jours_effectues": "Jours effectués",
            "nb_heures_sup": "Heures supplémentaires",
        }
        widgets = {
            "nb_jours_effectues": forms.NumberInput(attrs={"min": 0}),
            "nb_heures_sup": forms.NumberInput(attrs={"min": 0, "step": "0.25"}),
        }

    def clean_nb_heures_sup(self):
        heures = self.cleaned_data["nb_heures_sup"]
        if heures < 0:
            raise forms.ValidationError("Les heures supplémentaires ne peuvent pas être négatives.")
        return heures