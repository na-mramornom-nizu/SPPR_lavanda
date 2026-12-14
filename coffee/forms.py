import string

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import COST_LIMITS, COVER_COUNT, Cafe
from .selection import PRESET_NAMES
from .vikor import CRITERIA, DEFAULT_V


LOGIN_RULES = (
    "Логин может содержать до 20 символов — латинские буквы, цифры и знак "
    "подчёркивания (_). Регистр букв не важен."
)
PASSWORD_RULES = (
    "От 10 до 25 символов, включая минимум две цифры и один спецсимвол (например, ! или _). "
    "Буквы — только латинские. Пароль должен отличаться от логина."
)


class LoginField(forms.RegexField):
    def __init__(self):
        super().__init__(
            r"\A[A-Za-z0-9_]+\Z", label="Логин", strip=False, max_length=20,
            help_text=LOGIN_RULES,
            widget=forms.TextInput(attrs={"autocomplete": "username", "autocapitalize": "none"}),
            error_messages={
                "required": "Введите логин.",
                "invalid": "Используйте латинские буквы, цифры и знак подчёркивания (_).",
                "max_length": "Сократите логин до 20 символов.",
                "unique": "Этот логин уже занят. Выберите другой.",
            },
        )

    def clean(self, value):
        return super().clean(value).lower()


class SignupForm(UserCreationForm):
    username = LoginField()
    error_messages = {"password_mismatch": "Пароли не совпадают."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].label = "Пароль"
        self.fields["password1"].help_text = PASSWORD_RULES
        self.fields["password2"].label = "Повторите пароль"
        self.fields["password2"].help_text = "Введите тот же пароль ещё раз."
        for key in ("password1", "password2"):
            self.fields[key].widget.attrs.update(minlength=10, maxlength=25)

    def clean_password1(self):
        password = self.cleaned_data["password1"]
        allowed = string.ascii_letters + string.digits + string.punctuation + " "
        if not 10 <= len(password) <= 25:
            raise forms.ValidationError("Пароль должен содержать от 10 до 25 символов.")
        if any(c not in allowed for c in password):
            raise forms.ValidationError("Используйте символы английской клавиатуры и пробелы.")
        if sum(c in string.digits for c in password) < 2:
            raise forms.ValidationError("В пароле нужны хотя бы две цифры.")
        if not any(c in string.punctuation for c in password):
            raise forms.ValidationError("Добавьте спецсимвол, например ! или _.")
        username = self.cleaned_data.get("username") or ""
        if password.casefold() == username.casefold():
            raise forms.ValidationError("Пароль должен отличаться от логина.")
        return password


class LoginForm(AuthenticationForm):
    username = LoginField()
    error_messages = {
        "invalid_login": "Не удалось войти. Проверьте логин и пароль.",
        "inactive": "Учётная запись отключена.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # AuthenticationForm подставляет длину логина из модели пользователя.
        self.fields["username"].max_length = 20
        self.fields["username"].widget.attrs["maxlength"] = 20
        self.fields["password"].label = "Пароль"
        self.fields["password"].help_text = PASSWORD_RULES


class CafeForm(forms.ModelForm):
    class Meta:
        model = Cafe
        fields = ["name", "address", "available", "cover"] + [c.key for c in CRITERIA]

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.owner_id != owner.pk:
            raise ValueError("Можно менять только свои кофейни.")
        self.instance.owner = owner
        self.fields["cover"].widget = forms.RadioSelect(choices=[(i, i) for i in range(1, COVER_COUNT + 1)])
        for c in CRITERIA:
            field = self.fields[c.key]
            field.label, field.help_text = c.label, c.hint
            if c.key in COST_LIMITS:
                low, high = COST_LIMITS[c.key]
                field.widget.attrs.update(min=low, max=high)
            else:
                field.widget = forms.RadioSelect(choices=[(i, i) for i in range(1, 6)])

    def clean(self):
        data = super().clean()
        if "name" in data and "address" in data:
            duplicates = Cafe.objects.filter(
                owner=self.instance.owner, name=data["name"], address=data["address"]
            )
            if duplicates.exclude(pk=self.instance.pk).exists():
                raise forms.ValidationError("У вас уже есть кофейня с таким названием и адресом.")
        return data


class StrategyField(forms.DecimalField):
    def to_python(self, value):
        if isinstance(value, str):
            value = value.strip().replace(",", ".")
            if any(c not in "0123456789." for c in value):
                raise forms.ValidationError("Введите число от 0 до 1, например 0,5.")
        return super().to_python(value)


class PreferenceForm(forms.Form):
    preset = forms.ChoiceField(label="Сценарий", choices=PRESET_NAMES.items())
    max_price = forms.IntegerField(
        label="Максимальная цена, ₽", required=False,
        min_value=COST_LIMITS["price"][0], max_value=COST_LIMITS["price"][1],
    )
    max_walk = forms.IntegerField(
        label="Максимальное время пешком, мин", required=False,
        min_value=COST_LIMITS["walk"][0], max_value=COST_LIMITS["walk"][1],
    )
    v = StrategyField(
        label="Вес стратегии большинства критериев (v)", initial=DEFAULT_V,
        min_value=0, max_value=1, max_digits=5, decimal_places=4,
        widget=forms.TextInput(attrs={"inputmode": "decimal"}),
        help_text="Введите число от 0 до 1 с точностью до четырёх знаков после запятой.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for c in CRITERIA:
            self.fields[c.key] = forms.IntegerField(
                label=c.label, min_value=0, max_value=5,
                widget=forms.NumberInput(attrs={"type": "range", "step": 1}),
            )

    def clean(self):
        data = super().clean()
        if all(data.get(c.key) == 0 for c in CRITERIA):
            raise forms.ValidationError("Задайте вес больше нуля хотя бы для одного критерия.")
        return data
