from datetime import date

from django import forms

from .models import ShiftTemplate

QUARTER_CHOICES = [(1, "Q1"), (2, "Q2"), (3, "Q3"), (4, "Q4")]
QUARTER_COUNT_CHOICES = [
    (1, "One quarter"),
    (2, "Two quarters"),
    (3, "Three quarters"),
    (4, "All four quarters"),
]


class GenerateShiftsForm(forms.Form):
    template = forms.ModelChoiceField(queryset=ShiftTemplate.objects.all())
    year = forms.IntegerField(min_value=2000, max_value=2100, initial=date.today().year)
    start_quarter = forms.TypedChoiceField(
        choices=QUARTER_CHOICES, coerce=int, label="Starting quarter"
    )
    quarter_count = forms.TypedChoiceField(
        choices=QUARTER_COUNT_CHOICES, coerce=int, label="Number of quarters"
    )

    def clean(self):
        cleaned = super().clean()
        start, count = cleaned.get("start_quarter"), cleaned.get("quarter_count")
        if start and count and start + count - 1 > 4:
            raise forms.ValidationError(
                "The selected quarters run past the end of the year."
            )
        return cleaned
