from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


COST_LIMITS = {"price": (1, 5000), "walk": (0, 180), "wait": (0, 120)}
COVER_COUNT = 10


def integer(low=1, high=5, **kwargs):
    return models.PositiveSmallIntegerField(
        validators=[MinValueValidator(low), MaxValueValidator(high)], **kwargs
    )


class Cafe(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField("Название", max_length=60)
    address = models.CharField("Адрес", max_length=120)
    available = models.BooleanField("В меню есть лавандовый раф 300 мл", default=True)
    cover = integer(1, COVER_COUNT, verbose_name="Обложка", default=1)

    price = integer(*COST_LIMITS["price"])
    walk = integer(*COST_LIMITS["walk"])
    wait = integer(*COST_LIMITS["wait"])
    coffee = integer()
    lavender = integer()
    texture = integer()
    seating = integer()
    quiet = integer()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["owner", "name", "address"], name="unique_owner_cafe")
        ]


class Selection(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    snapshot = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
