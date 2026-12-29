from django.urls import path

from .views import (
    CajeroCrearView,
    CajeroEditarView,
    CambiarPasswordView,
    EquipoView,
    RegistroNegocioView,
    SucursalCrearView,
    SucursalEditarView,
)

app_name = "cuentas"

urlpatterns = [
    path("registro/", RegistroNegocioView.as_view(), name="registro_negocio"),
    path("equipo/", EquipoView.as_view(), name="equipo"),
    path("equipo/sucursales/nueva/", SucursalCrearView.as_view(), name="sucursal_crear"),
    path("equipo/sucursales/<int:pk>/", SucursalEditarView.as_view(), name="sucursal_editar"),
    path("equipo/cajeros/nuevo/", CajeroCrearView.as_view(), name="cajero_crear"),
    path("equipo/cajeros/<int:pk>/", CajeroEditarView.as_view(), name="cajero_editar"),
    path("cuenta/cambiar-password/", CambiarPasswordView.as_view(), name="cambiar_password"),
]
