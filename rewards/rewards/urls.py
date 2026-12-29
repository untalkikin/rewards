"""
URL configuration for rewards project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

admin.site.has_permission = lambda request: request.user.is_active and request.user.is_superuser

urlpatterns = [
    path("wallets/apple/", include("wallets.urls")),
    path("suscripcion/", include("billing.urls")),
    path('admin/', admin.site.urls),
    path('login/', auth_views.LoginView.as_view(
        template_name='registration/login.html',
        extra_context={'registro_negocios_abierto': settings.BILLING_ENFORCE_SUBSCRIPTION},
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('', include('core.urls')),
    path('', include('lealtad.urls')),
    path('', include('compras.urls')),
    path('', include('costumers.urls')),
    path('', include('cuentas.urls')),
    path('', include('stores.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
