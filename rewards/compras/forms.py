from decimal import Decimal
from urllib.parse import unquote, urlsplit

from django import forms


class BuscarClienteForm(forms.Form):
    codigo = forms.CharField(
        label="Código de tarjeta / QR",
        max_length=500,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "autofocus": True,
            "placeholder": "Escanea o escribe el código",
        }),
    )

    def clean_codigo(self):
        """El QR contiene la URL de la tarjeta (/tarjeta/<codigo>/). La cámara
        ya extrae el código en el navegador; un lector USB o un pegado manual
        entregan la URL completa."""
        texto = self.cleaned_data["codigo"].strip()
        try:
            partes = [p for p in urlsplit(texto).path.split("/") if p]
        except ValueError:
            return texto
        if "tarjeta" in partes[:-1]:
            return unquote(partes[partes.index("tarjeta") + 1])
        return texto


class RegistrarCompraForm(forms.Form):
    monto = forms.DecimalField(
        label="Monto de la compra",
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
    )
    referencia = forms.CharField(
        label="Referencia / ticket (opcional)",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
