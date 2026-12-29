from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from billing.models import Suscripcion
from costumers.models import Costumer
from locations.models import Sucursal
from stores.models import Store

from .models import Perfil, Rol

CLAVE = "Clave-segura-99"


class EquipoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.store = Store.objects.create(name="A")
        cls.other = Store.objects.create(name="B")
        cls.branch = Sucursal.objects.create(store=cls.store, nombre="A1")
        cls.other_branch = Sucursal.objects.create(store=cls.other, nombre="B1")
        cls.owner = Perfil.objects.create(user=User.objects.create_user("dueno", password=CLAVE), store=cls.store, rol=Rol.DUENO)
        cls.cashier = Perfil.objects.create(user=User.objects.create_user("caja", password=CLAVE), store=cls.store, rol=Rol.CAJERO)
        cls.other_cashier = Perfil.objects.create(user=User.objects.create_user("ajeno", password=CLAVE), store=cls.other, rol=Rol.CAJERO, sucursal=cls.other_branch)

    def setUp(self):
        self.client.force_login(self.owner.user)

    def test_owner_creates_branch_and_working_cashier(self):
        self.client.post(reverse("cuentas:sucursal_crear"), {"nombre": "A2", "activa": "on", "store": self.other.pk})
        branch = Sucursal.objects.get(nombre="A2")
        self.assertEqual(branch.store, self.store)
        response = self.client.post(reverse("cuentas:cajero_crear"), {"username": "nuevo", "sucursal": branch.pk, "password1": CLAVE, "password2": CLAVE})
        self.assertRedirects(response, reverse("cuentas:equipo"))
        perfil = Perfil.objects.get(user__username="nuevo")
        self.assertEqual((perfil.store, perfil.rol, perfil.sucursal), (self.store, Rol.CAJERO, branch))
        self.assertFalse(perfil.user.is_staff)
        self.client.logout()
        self.assertTrue(self.client.login(username="nuevo", password=CLAVE))
        self.assertEqual(self.client.get(reverse("compras:buscar_cliente")).status_code, 200)

    def test_cashier_form_rejects_bad_input(self):
        for data in ({"username": "x1", "sucursal": self.other_branch.pk, "password1": CLAVE, "password2": CLAVE},
                     {"username": "CAJA", "sucursal": self.branch.pk, "password1": CLAVE, "password2": CLAVE},
                     {"username": "x2", "sucursal": self.branch.pk, "password1": "123", "password2": "123"}):
            self.assertEqual(self.client.post(reverse("cuentas:cajero_crear"), data).status_code, 200)
        self.assertEqual(Perfil.objects.count(), 3)

    def test_owner_assigns_missing_branch_and_resets_password(self):
        self.assertContains(self.client.get(reverse("cuentas:equipo")), "Sin sucursal")
        url = reverse("cuentas:cajero_editar", args=[self.cashier.pk])
        self.assertEqual(self.client.post(url, {"sucursal": "", "activo": "on"}).status_code, 200)
        self.client.post(url, {"sucursal": self.branch.pk, "activo": "on"})
        self.cashier.refresh_from_db()
        self.assertEqual(self.cashier.sucursal, self.branch)
        self.assertTrue(get_user_model().objects.get(username="caja").check_password(CLAVE))
        self.assertEqual(self.client.post(url, {"sucursal": self.branch.pk, "activo": "on", "nueva_password": "123"}).status_code, 200)
        self.client.post(url, {"sucursal": self.branch.pk, "nueva_password": "Otra-clave-77"})
        self.cashier.refresh_from_db()
        self.assertFalse(self.cashier.activo)
        self.assertTrue(get_user_model().objects.get(username="caja").check_password("Otra-clave-77"))

    def test_scope(self):
        for url in (reverse("cuentas:cajero_editar", args=[self.other_cashier.pk]),
                    reverse("cuentas:cajero_editar", args=[self.owner.pk]),
                    reverse("cuentas:sucursal_editar", args=[self.other_branch.pk])):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, {}).status_code, 404)
        self.assertNotContains(self.client.get(reverse("cuentas:equipo")), "ajeno")
        self.client.force_login(self.cashier.user)
        self.assertEqual(self.client.get(reverse("cuentas:equipo")).status_code, 403)

    def test_search_accepts_full_card_url(self):
        customer = Costumer.objects.create(store=self.store, nombre="C", telefono="1", email="c@example.test")
        self.cashier.sucursal = self.branch
        self.cashier.save()
        self.client.force_login(self.cashier.user)
        destino = reverse("compras:cliente_detail", args=[customer.card_code])
        largo = "https://un-subdominio-largo.ejemplo-de-dominio.com.mx"
        for texto in (customer.card_code, f" {largo}/tarjeta/{customer.card_code}/ ", f"{largo}/tarjeta/{customer.card_code}?a=1"):
            self.assertRedirects(self.client.post(reverse("compras:buscar_cliente"), {"codigo": texto}), destino)
        for texto in ("https://x.test/tarjeta/", "https://[mal", "nada"):
            self.assertEqual(self.client.post(reverse("compras:buscar_cliente"), {"codigo": texto}).status_code, 200)


class RegistroTests(TestCase):
    datos = {"negocio": "Nuevo", "sucursal": "Matriz", "email": "n@example.test", "username": "nuevo", "password1": CLAVE, "password2": CLAVE}

    def cliente(self, store, telefono):
        return {"store": store.pk, "nombre": "C", "telefono": telefono, "email": f"{telefono}@example.test", "pin": "1234", "pin_confirmacion": "1234"}

    @override_settings(BILLING_ENFORCE_SUBSCRIPTION=False)
    def test_closed_when_subscription_not_enforced(self):
        self.assertEqual(self.client.post(reverse("cuentas:registro_negocio"), self.datos).status_code, 404)
        self.assertEqual(Store.objects.count(), 0)

    @override_settings(BILLING_ENFORCE_SUBSCRIPTION=True)
    def test_signup_grants_no_access_until_active(self):
        self.assertEqual(self.client.get(reverse("cuentas:registro_negocio")).status_code, 200)
        self.assertRedirects(self.client.post(reverse("cuentas:registro_negocio"), self.datos), reverse("billing:panel"))
        self.assertRedirects(self.client.get(reverse("cuentas:equipo")), reverse("billing:panel"))
        user = get_user_model().objects.get(username="nuevo")
        self.assertFalse(user.is_staff or user.is_superuser)
        Suscripcion.objects.filter(store=user.perfil.store).update(estado="PRUEBA", vigente_hasta=timezone.now() + timedelta(days=30))
        self.assertEqual(self.client.get(reverse("cuentas:equipo")).status_code, 200)

    @override_settings(BILLING_ENFORCE_SUBSCRIPTION=True)
    def test_customers_only_join_businesses_with_valid_subscription(self):
        store = Store.objects.create(name="S")
        url = reverse("costumers:mi_cuenta")
        self.assertContains(self.client.post(url, self.cliente(store, "1")), "no está recibiendo registros")
        sub = Suscripcion.objects.create(store=store, estado="ACTIVA", vigente_hasta=timezone.now() + timedelta(days=1))
        self.assertRedirects(self.client.post(url, self.cliente(store, "1")), url)
        sub.vigente_hasta = timezone.now() - timedelta(seconds=1)
        sub.save()
        self.assertEqual(self.client.get(url).context["costumer"].telefono, "1")
        self.client.logout()
        self.assertEqual(self.client.post(url, self.cliente(store, "2")).status_code, 200)
        self.client.post(reverse("costumers:login"), {"store": store.pk, "telefono": "1", "pin": "1234"})
        self.assertIn("costumer_id", self.client.session)
