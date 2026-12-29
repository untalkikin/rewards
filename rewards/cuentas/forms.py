from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import BaseUserCreationForm, PasswordChangeForm, UsernameField
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from billing.models import Suscripcion
from locations.models import Sucursal
from stores.models import Store

from .models import Perfil, Rol


def _estilo_bootstrap(form):
    for field in form.fields.values():
        if isinstance(field.widget, forms.CheckboxInput):
            clase = "form-check-input"
        elif isinstance(field.widget, forms.Select):
            clase = "form-select"
        else:
            clase = "form-control"
        field.widget.attrs.setdefault("class", clase)


class CambiarPasswordForm(PasswordChangeForm):
    """Mismo PasswordChangeForm de Django, con clases de Bootstrap para que
    combine con el resto de los formularios del panel."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilo_bootstrap(self)


class UsuarioForm(BaseUserCreationForm):
    """Usuario + contraseña validada. Rechaza nombres que solo difieren en
    mayúsculas de uno existente."""

    class Meta:
        model = get_user_model()
        fields = ["username"]
        field_classes = {"username": UsernameField}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilo_bootstrap(self)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ese nombre de usuario ya está ocupado.")
        return username


class CajeroCrearForm(UsuarioForm):
    sucursal = forms.ModelChoiceField(queryset=Sucursal.objects.none())

    field_order = ["username", "sucursal", "password1", "password2"]

    def __init__(self, *args, store, **kwargs):
        super().__init__(*args, **kwargs)
        self.store = store
        self.fields["sucursal"].queryset = Sucursal.objects.filter(store=store, activa=True)

    @transaction.atomic
    def save(self):
        user = super().save()
        return Perfil.objects.create(
            user=user, store=self.store, rol=Rol.CAJERO, sucursal=self.cleaned_data["sucursal"],
        )


class CajeroEditarForm(forms.ModelForm):
    """Reasigna sucursal, activa/desactiva y, opcionalmente, restablece la
    contraseña de un cajero del negocio."""

    nueva_password = forms.CharField(
        label="Nueva contraseña (vacío = no cambiarla)", required=False, strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = Perfil
        fields = ["sucursal", "activo"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sucursal"].queryset = Sucursal.objects.filter(store=self.instance.store)
        self.fields["sucursal"].required = True
        self.fields["sucursal"].help_text = ""
        _estilo_bootstrap(self)

    def clean_nueva_password(self):
        password = self.cleaned_data["nueva_password"]
        if password:
            validate_password(password, self.instance.user)
        return password

    @transaction.atomic
    def save(self, commit=True):
        perfil = super().save(commit)
        if self.cleaned_data["nueva_password"]:
            perfil.user.set_password(self.cleaned_data["nueva_password"])
            perfil.user.save(update_fields=["password"])
        return perfil


class SucursalForm(forms.ModelForm):
    class Meta:
        model = Sucursal
        fields = ["nombre", "direccion", "telefono", "activa"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _estilo_bootstrap(self)


class RegistroNegocioForm(UsuarioForm):
    """Alta autónoma: negocio, primera sucursal, dueño y suscripción SIN
    activar. No concede acceso: eso lo decide la suscripción."""

    negocio = forms.CharField(label="Nombre del negocio", max_length=255)
    sucursal = forms.CharField(label="Nombre de tu primera sucursal", max_length=100, initial="Matriz")
    email = forms.EmailField(label="Correo")

    field_order = ["negocio", "sucursal", "email", "username", "password1", "password2"]

    class Meta(UsuarioForm.Meta):
        fields = ["username", "email"]

    @transaction.atomic
    def save(self):
        user = super().save()
        store = Store.objects.create(name=self.cleaned_data["negocio"], email=user.email)
        Sucursal.objects.create(store=store, nombre=self.cleaned_data["sucursal"])
        Perfil.objects.create(user=user, store=store, rol=Rol.DUENO)
        Suscripcion.objects.create(store=store)
        return user
