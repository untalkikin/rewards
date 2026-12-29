from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import PasswordChangeView
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View

from locations.models import Sucursal
from stores.access import staff_store

from .forms import (
    CajeroCrearForm,
    CajeroEditarForm,
    CambiarPasswordForm,
    RegistroNegocioForm,
    SucursalForm,
)
from .mixins import DuenoRequiredMixin
from .models import Perfil, Rol


class CambiarPasswordView(PasswordChangeView):
    """Cambio de contraseña del usuario de staff (cajero/dueño) logueado.
    PasswordChangeView ya exige login y llama a update_session_auth_hash,
    así que la sesión actual no se cierra al cambiar la contraseña."""

    form_class = CambiarPasswordForm
    template_name = "cuentas/cambiar_password.html"
    success_url = reverse_lazy("core:dashboard")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Tu contraseña se actualizó correctamente.")
        return response


class RegistroNegocioView(View):
    """Alta pública de negocios. Solo existe cuando la suscripción es
    obligatoria: de lo contrario cualquiera obtendría acceso completo gratis."""

    template_name = "cuentas/registro_negocio.html"

    def dispatch(self, request, *args, **kwargs):
        if not settings.BILLING_ENFORCE_SUBSCRIPTION:
            raise Http404
        if request.user.is_authenticated:
            return redirect("core:dashboard")
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        return render(request, self.template_name, {"form": RegistroNegocioForm()})

    def post(self, request):
        form = RegistroNegocioForm(request.POST)
        if form.is_valid():
            login(request, form.save(), backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, "Tu negocio quedó registrado. Falta activar tu suscripción.")
            return redirect("billing:panel")
        return render(request, self.template_name, {"form": form})


class EquipoView(DuenoRequiredMixin, View):
    """Sucursales y cajeros del negocio del dueño."""

    def get(self, request):
        store = staff_store(request)
        return render(request, "cuentas/equipo.html", {
            "sucursales": Sucursal.objects.filter(store=store).order_by("nombre"),
            "cajeros": Perfil.objects.filter(store=store, rol=Rol.CAJERO)
                .select_related("user", "sucursal").order_by("user__username"),
        })


class _FormularioEquipoView(DuenoRequiredMixin, View):
    """Alta/edición: las subclases arman el formulario, siempre limitado al
    negocio del dueño."""

    titulo = ""

    def get_form(self, request, data=None, **kwargs):
        raise NotImplementedError

    def get(self, request, **kwargs):
        return self._render(request, self.get_form(request, **kwargs))

    def post(self, request, **kwargs):
        form = self.get_form(request, request.POST, **kwargs)
        if form.is_valid():
            form.save()
            messages.success(request, "Los cambios se guardaron correctamente.")
            return redirect("cuentas:equipo")
        return self._render(request, form)

    def _render(self, request, form):
        return render(request, "cuentas/equipo_form.html", {"form": form, "titulo": self.titulo})


class SucursalCrearView(_FormularioEquipoView):
    titulo = "Nueva sucursal"

    def get_form(self, request, data=None):
        return SucursalForm(data, instance=Sucursal(store=staff_store(request)))


class SucursalEditarView(_FormularioEquipoView):
    titulo = "Editar sucursal"

    def get_form(self, request, data=None, *, pk):
        return SucursalForm(data, instance=get_object_or_404(Sucursal, pk=pk, store=staff_store(request)))


class CajeroCrearView(_FormularioEquipoView):
    titulo = "Nuevo cajero"

    def get_form(self, request, data=None):
        return CajeroCrearForm(data, store=staff_store(request))


class CajeroEditarView(_FormularioEquipoView):
    titulo = "Editar cajero"

    def get_form(self, request, data=None, *, pk):
        perfil = get_object_or_404(Perfil, pk=pk, store=staff_store(request), rol=Rol.CAJERO)
        self.titulo = f"Editar cajero: {perfil.user.get_username()}"
        return CajeroEditarForm(data, instance=perfil)
