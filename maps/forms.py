# Форма карты

from django import forms

from .validators import DESCRIPTION_MAX, NAME_MAX


class MapForm(forms.Form):
    name = forms.CharField(
        label="Название",
        max_length=NAME_MAX,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Например, Офис на Ленина"}
        ),
    )
    description = forms.CharField(
        label="Описание",
        required=False,
        max_length=DESCRIPTION_MAX,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            return
        for name in self.errors:
            if name in self.fields:
                widget = self.fields[name].widget
                widget.attrs["class"] = f"{widget.attrs.get('class', '')} is-invalid".strip()
