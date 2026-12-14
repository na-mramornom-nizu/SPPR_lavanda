from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .forms import CafeForm, LoginForm, PreferenceForm, SignupForm
from .models import Cafe, Selection
from .vikor import CRITERIA, DEFAULT_V


CAFE = dict(
    name="Мята", address="Лесная, 3", available=True, cover=2,
    price=320, walk=7, wait=10, coffee=5, lavender=4, texture=3, seating=2, quiet=1,
)
WEIGHTS = {c.key: 1 for c in CRITERIA}


class FormTests(TestCase):
    def test_account(self):
        data = dict(username="Raf_22", password1="Raf Coffee12!", password2="Raf Coffee12!")
        signup = SignupForm(data)
        self.assertTrue(signup.is_valid(), signup.errors)
        owner = signup.save()
        self.assertEqual(owner.username, "raf_22")
        login = LoginForm(data=dict(username="RAF_22", password=data["password1"]))
        self.assertTrue(login.is_valid(), login.errors)
        self.assertEqual(login.get_user(), owner)
        for username in ("RAF_22", "Лаванда", "user name", "bob!", "x" * 21):
            with self.subTest(username=username):
                self.assertIn("username", SignupForm(dict(data, username=username)).errors)

    def test_password_rules(self):
        for password in (
            "tiny12!", "xx12!" * 6, "badLatinЯ12!", "oneDigit1!",
            "noSymbols12", "same_name12",
        ):
            with self.subTest(password=password):
                form = SignupForm(dict(username="SAME_NAME12", password1=password, password2=password))
                self.assertIn("password1", form.errors)
        mismatch = SignupForm(dict(username="guest", password1="Lavanda12!", password2="Lavanda12?"))
        self.assertIn("password2", mismatch.errors)

    def test_limits_and_initial_values(self):
        owner = get_user_model().objects.create_user("test")
        form = CafeForm(owner=owner)
        self.assertNotIn("owner", form.fields)
        self.assertEqual(form["cover"].value(), 1)
        self.assertTrue(form["available"].value())
        for c in CRITERIA:
            self.assertIsNone(form[c.key].value())
        invalid = dict(CAFE, name="М" * 61, address="л" * 121, cover=11, price=0,
                       walk=181, wait=121, coffee=0, lavender=6, texture="1.5", quiet="")
        errors = CafeForm(invalid, owner=owner).errors
        self.assertEqual(set(errors), set(invalid) - {"available", "seating"})

    def test_duplicate_cafe_per_owner(self):
        first = get_user_model().objects.create_user("first")
        second = get_user_model().objects.create_user("second")
        cafe = CafeForm(dict(CAFE, owner=second.pk), owner=first).save()
        self.assertEqual(cafe.owner, first)
        self.assertFalse(CafeForm(CAFE, owner=first).is_valid())
        self.assertTrue(CafeForm(CAFE, owner=first, instance=cafe).is_valid())
        self.assertTrue(CafeForm(CAFE, owner=second).is_valid())

    def test_preferences(self):
        for v in ("0.5625", "0,5625"):
            form = PreferenceForm(dict(WEIGHTS, preset="custom", v=v))
            self.assertTrue(form.is_valid(), form.errors)
            self.assertEqual(form.cleaned_data["v"], DEFAULT_V)
        ignored = {key: 0 for key in WEIGHTS}
        self.assertTrue(PreferenceForm(dict(ignored, preset="custom", v="0")).non_field_errors())
        self.assertIn("v", PreferenceForm(dict(WEIGHTS, preset="custom", v="0e99999")).errors)
        data = dict(WEIGHTS, preset="custom", max_walk=181, max_price=5001, price=6, wait=-1, v="0.56251")
        self.assertEqual(set(PreferenceForm(data).errors), {"max_walk", "max_price", "price", "wait", "v"})


class AccessTests(TestCase):
    def test_guest_must_sign_in(self):
        private_pages = (
            "/", "/?demo=1&preset=taste", "/result/?preset=speed", "/guide/", "/cafes/", "/cafes/new/",
            "/cafes/1/edit/", "/history/", "/history/1/",
        )
        for path in private_pages:
            with self.subTest(path=path):
                response = self.client.get(path, follow=True)
                self.assertTemplateUsed(response, "account.html")
                self.assertEqual(response.context["next"], path)
                self.assertNotContains(response, 'id="menu"')
        for path in ("/", "/cafes/import/", "/cafes/1/delete/", "/account/close/"):
            with self.subTest(post=path):
                self.assertRedirects(self.client.post(path), f"/login/?next={path}")
        self.assertEqual(self.client.get("/health/").content, b"ok")

    def test_signup_logout_and_return_to_requested_page(self):
        password = "Raf_Coffee12!"
        response = self.client.post(reverse("signup"), {
            "username": "visitor", "password1": password, "password2": password,
        })
        self.assertRedirects(response, reverse("catalog"))
        self.assertRedirects(self.client.post(reverse("logout")), reverse("login"))
        path = "/result/?demo=1&preset=taste"
        login_page = self.client.get(path, follow=True)
        result = self.client.post(reverse("login"), {
            "username": "visitor", "password": password, "next": login_page.context["next"],
        }, follow=True)
        self.assertEqual(result.context["result"]["recommended"], ["Кофе с молоком"])
        self.assertFalse(Cafe.objects.exists())


class ServiceTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user("owner")
        self.client.force_login(self.owner)

    def test_demo_requires_opt_in_to_import(self):
        url = reverse("import_demo")
        self.client.get(reverse("pick"), {"demo": 1})
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertFalse(Cafe.objects.exists())
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(Cafe.objects.filter(owner=self.owner).count(), 10)
        self.assertFalse(Selection.objects.exists())

    def test_example_ranking_for_each_preset(self):
        choices = {
            "balance": ["Все дома"],
            "taste": ["Кофе с молоком"],
            "speed": ["Кофе 24 часа", "По пути"],
            "calm": ["Тихий двор", "Все дома"],
        }
        for preset, names in choices.items():
            with self.subTest(preset=preset):
                result = self.client.get(reverse("selection_result"), {"demo": 1, "preset": preset}).context["result"]
                self.assertEqual(len(result["rows"]), 10)
                self.assertEqual(result["dq"], 1 / 9)
                self.assertEqual(result["recommended"], names)

    def test_private_catalog_and_selection(self):
        other = get_user_model().objects.create_user("other")
        private = Cafe.objects.create(owner=other, **dict(CAFE, name="Секретное место"))
        saved = Selection.objects.create(owner=other, snapshot={})
        self.assertFalse(self.client.get(reverse("catalog")).context["cafes"])
        self.assertTrue(self.client.get(reverse("pick")).context["empty"])
        self.assertFalse(self.client.get(reverse("history")).context["page"].object_list)
        url = reverse("saved", args=[saved.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        for action in ("cafe_edit", "cafe_delete"):
            response = self.client.post(reverse(action, args=[private.pk]), CAFE)
            self.assertEqual(response.status_code, 404)
        private.refresh_from_db()
        self.assertEqual(private.name, "Секретное место")

    def test_account_removal_requires_password_and_only_affects_current_owner(self):
        password = "Raf_22!Coffee"
        self.owner.set_password(password)
        self.owner.save()
        self.client.force_login(self.owner)
        other = get_user_model().objects.create_user("other")
        for owner in (self.owner, other):
            Cafe.objects.create(owner=owner, **CAFE)
            Selection.objects.create(owner=owner, snapshot={})
        url = reverse("close_account")
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url, {"password": "wrong"})
        self.assertEqual(Cafe.objects.count(), 2)
        self.client.post(url, {"password": password, "owner": other.pk})
        self.assertFalse(get_user_model().objects.filter(pk=self.owner.pk).exists())
        self.assertEqual(Cafe.objects.get().owner, other)
        self.assertEqual(Selection.objects.get().owner, other)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_filter_before_ranking(self):
        Cafe.objects.create(owner=self.owner, **CAFE)
        Cafe.objects.create(owner=self.owner, **dict(CAFE, name="Юг", price=310))
        Cafe.objects.create(owner=self.owner, **dict(CAFE, name="Запад", price=330, walk=8, available=False))
        url = reverse("selection_result")
        result = self.client.get(url, {"preset": "balance", "max_price": 320, "max_walk": 7}).context["result"]
        self.assertEqual(result["recommended"], ["Юг"])
        self.assertEqual(result["dq"], 1)
        self.assertEqual(result["rows"][0]["contributions"][0]["worst"], 320)
        self.assertEqual(len(result["excluded"][0]["reasons"]), 3)
        for limit in (300, 310):
            context = self.client.get(url, {"preset": "balance", "max_price": limit}).context
            self.assertFalse(context["result"]["recommended"])
            self.assertTrue(context["token"])

    def test_history_keeps_original_values(self):
        self.client.post(reverse("cafe_new"), CAFE)
        cafe = Cafe.objects.get(owner=self.owner)
        Cafe.objects.create(owner=self.owner, **dict(CAFE, name="Юг", price=330))
        url = reverse("selection_result") + "?preset=balance"
        token = self.client.get(url).context["token"]
        self.client.post(url, {"token": token})
        saved = Selection.objects.get(owner=self.owner)
        self.client.post(reverse("cafe_edit", args=[cafe.pk]), dict(CAFE, price=350))
        self.client.post(url, {"token": token})
        self.assertEqual(Selection.objects.count(), 1)
        self.client.post(reverse("cafe_delete", args=[cafe.pk]))
        self.assertFalse(Cafe.objects.filter(pk=cafe.pk).exists())
        result = self.client.get(reverse("saved", args=[saved.pk])).context["result"]
        self.assertEqual(result["recommended"], ["Мята"])
        self.assertEqual(result["rows"][0]["price"], 320)

    def test_setup_has_five_choices_and_does_not_rank(self):
        for params in ({}, {"demo": 1, "preset": "speed"}):
            response = self.client.get(reverse("pick"), params)
            self.assertContains(response, 'type="radio" name="preset"', count=5)
            self.assertContains(response, "Рассчитать подбор")
            self.assertNotContains(response, "Рейтинг кофеен")
            self.assertNotIn("result", response.context)
        self.assertRedirects(self.client.get(reverse("selection_result")), reverse("pick"))

    def test_presets_control_their_weights_and_custom_keeps_its_name(self):
        url = reverse("selection_result")
        params = dict(WEIGHTS, preset="taste", demo="1")
        result = self.client.get(url, params).context["result"]
        self.assertEqual(result["params"]["coffee"], 5)
        params.update({key: 2 for key in WEIGHTS}, preset="custom")
        result = self.client.get(url, params).context["result"]
        self.assertEqual(result["preset"], "Пользовательский")
        self.assertEqual(result["recommended"], ["Все дома"])
        for bad in (dict(params, preset="unknown"), dict(params, **dict.fromkeys(WEIGHTS, 0))):
            response = self.client.get(url, bad)
            self.assertTemplateUsed(response, "pick.html")
            self.assertTrue(response.context["form"].errors)
            self.assertNotIn("token", response.context)

    def test_save_example_and_empty_result_in_personal_history(self):
        for price in (500, 300, 100):
            url = reverse("selection_result") + f"?demo=1&preset=taste&max_price={price}"
            initial = self.client.get(url)
            self.assertNotContains(initial, "Рассчитать подбор")
            self.assertContains(initial, "Сохранить подбор")
            response = self.client.post(url, {"token": initial.context["token"]}, follow=True)
            record = Selection.objects.filter(owner=self.owner).latest("pk")
            self.assertEqual(record.snapshot["source"], "example")
            self.assertEqual(record.snapshot["params"]["max_price"], price)
            self.assertContains(response, reverse("saved", args=[record.pk]))
            detail = self.client.get(reverse("saved", args=[record.pk]))
            self.assertContains(detail, "Сохранённый подбор")
            if price < 500:
                self.assertContains(detail, record.snapshot["outcome"])
        self.assertFalse(Cafe.objects.exists())
