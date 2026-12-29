from django.conf import settings
from django.db.models import Exists, OuterRef
from django.utils import timezone

from stores.models import Store

from .models import Suscripcion


def negocios_operativos():
    """Negocios que pueden recibir clientes nuevos. Mientras el cobro no sea
    obligatorio son todos; después, solo los que tienen suscripción vigente
    (misma regla que Suscripcion.permite_acceso)."""
    if not settings.BILLING_ENFORCE_SUBSCRIPTION:
        return Store.objects.all()
    vigente = Suscripcion.objects.filter(
        store=OuterRef("pk"),
        estado__in=[Suscripcion.Estado.ACTIVA, Suscripcion.Estado.PRUEBA],
        vigente_hasta__gt=timezone.now(),
    )
    return Store.objects.filter(Exists(vigente))
