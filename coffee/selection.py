"""Правила допуска кофеен и готовые наборы предпочтений."""

from collections import Counter
from dataclasses import dataclass

from .vikor import CRITERIA, rank

KEYS = tuple(c.key for c in CRITERIA)


@dataclass(frozen=True)
class Preset:
    key: str
    name: str
    description: str
    scores: tuple[int, ...]

    @property
    def weights(self):
        return dict(zip(KEYS, self.scores, strict=True))


PRESETS = (
    Preset("balance", "Баланс", "Все критерии равны", (2, 2, 2, 2, 2, 2, 2, 2)),
    Preset("taste", "Вкус", "Вкус и текстура", (1, 1, 1, 5, 5, 5, 1, 1)),
    Preset("speed", "Скорость", "Путь и ожидание", (2, 5, 5, 1, 1, 1, 1, 1)),
    Preset("calm", "Тишина", "Тишина и посадка", (1, 1, 1, 1, 1, 1, 4, 5)),
)


PRESET_NAMES = {p.key: p.name for p in PRESETS} | {"custom": "Пользовательский"}


def example_cafes():
    """Вымышленные данные. Время пути отсчитывается от метро «Маяковская»."""
    examples = [
        ("Все дома",       "ул. Маяковского, 12",  340,  8,  6, 4, 5, 4, 5, 4),
        ("Кофе 24 часа",   "Невский пр., 92",      290,  3,  4, 3, 3, 3, 3, 2),
        ("Тихий двор",     "наб. Фонтанки, 40",    380, 12, 10, 4, 4, 4, 5, 5),
        ("Кофе с молоком", "ул. Рубинштейна, 21",  420, 15, 12, 5, 5, 5, 4, 3),
        ("Место у окна",   "ул. Восстания, 14",    390, 10,  8, 5, 3, 5, 5, 4),
        ("По пути",        "Стремянная ул., 11",   310,  6,  5, 5, 4, 3, 2, 2),
        ("Зёрна",          "ул. Жуковского, 18",   355,  9,  7, 3, 5, 5, 4, 4),
        ("На Фонтанке",    "наб. Фонтанки, 47",    325, 13,  4, 5, 3, 4, 3, 3),
        ("Доброе утро",    "Литейный пр., 60",     405, 11,  9, 4, 5, 5, 5, 3),
        ("Свои люди",      "Пушкинская ул., 9",    360,  7,  9, 4, 4, 3, 4, 5),
    ]
    return [
        dict(name=name, address=address, cover=i, available=True, **dict(zip(KEYS, values, strict=True)))
        for i, (name, address, *values) in enumerate(examples, 1)
    ]


def compare(cafes, preferences):
    weights = {key: preferences[key] for key in KEYS}
    max_price, max_walk = preferences["max_price"], preferences["max_walk"]
    eligible, excluded = [], []
    for cafe in cafes:
        reasons = []
        if not cafe["available"]:
            reasons.append("Нет лавандового рафа 300 мл")
        if max_price is not None and cafe["price"] > max_price:
            reasons.append(f"Цена {cafe['price']} ₽ выше лимита {max_price} ₽")
        if max_walk is not None and cafe["walk"] > max_walk:
            reasons.append(f"Идти {cafe['walk']} мин при лимите {max_walk} мин")
        if reasons:
            excluded.append(dict(cafe, reasons=reasons))
        else:
            eligible.append(cafe)

    result = {
        "preset": PRESET_NAMES[preferences["preset"]],
        "params": dict(preferences, v=str(preferences["v"])),
        "rows": eligible,
        "excluded": excluded,
        "recommended": [],
    }
    if len(eligible) >= 2:
        result.update(rank(eligible, weights, preferences["v"]))
        counts = Counter(c["name"].casefold() for c in eligible)
        for row in result["rows"]:
            name = row["name"]
            row["label"] = f"{name} ({row['address']})" if counts[name.casefold()] > 1 else name
            if row["selected"]:
                result["recommended"].append(row["label"])
    return result
