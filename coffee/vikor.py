"""VIKOR по Papathanasiou и Ploskas, Multiple Criteria Decision Aid, § 2.2."""

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction


@dataclass(frozen=True)
class Criterion:
    key: str
    label: str
    unit: str
    minimize: bool
    hint: str


CRITERIA = (
    Criterion("price", "Цена рафа", "₽", True,
              "Укажите цену порции 300 мл в рублях."),
    Criterion("walk", "Путь пешком", "мин", True,
              "Укажите время в пути от одной и той же точки до каждой кофейни."),
    Criterion("wait", "Ожидание заказа", "мин", True,
              "Укажите, сколько минут проходит от заказа до получения рафа."),
    Criterion("coffee", "Вкус кофе", "из 5", False,
              "Поставьте 1, если вкус кофе вам совсем не нравится, и 5, если очень нравится."),
    Criterion("lavender", "Баланс лаванды", "из 5", False,
              "Поставьте 1, если лаванды слишком много или мало, и 5, если её в самый раз."),
    Criterion("texture", "Текстура рафа", "из 5", False,
              "Поставьте 1 за неприятную текстуру и 5 за идеальную для вас."),
    Criterion("seating", "Удобство посадки", "из 5", False,
              "Поставьте 1, если вам неудобно сидеть, и 5, если очень удобно."),
    Criterion("quiet", "Тишина в зале", "из 5", False,
              "Поставьте 1, если вам слишком шумно, и 5, если в зале тихо."),
)
DEFAULT_V = Decimal("0.5625")  # (n + 1) / (2n) при n = 8


def _gap(value, best, worst):
    """При нулевом размахе все варианты одинаково хороши по этому показателю."""
    return Fraction(value - best, worst - best) if best != worst else Fraction(0)


def rank(cafes, weights, v=DEFAULT_V):
    """Сравнить допущенные кофейни и отметить компромиссные варианты."""
    if len(cafes) < 2:
        raise ValueError("Для сравнения нужны хотя бы две кофейни.")
    v = Fraction(str(v))
    if not 0 <= v <= 1:
        raise ValueError("Параметр v должен быть от 0 до 1.")
    scores = [weights[c.key] for c in CRITERIA]
    if any(type(w) is not int or not 0 <= w <= 5 for w in scores):
        raise ValueError("Веса должны быть целыми числами от 0 до 5.")
    total = sum(scores)
    if not total:
        raise ValueError("Укажите положительный вес хотя бы для одного критерия.")

    # 1. Лучшее и худшее значения в сравниваемой группе.
    bounds = {}
    for c in CRITERIA:
        values = [cafe[c.key] for cafe in cafes]
        low, high = min(values), max(values)
        bounds[c.key] = (low, high) if c.minimize else (high, low)

    # 2. Суммарная потеря S и наибольшая потеря R.
    rows = []
    for cafe in cafes:
        contributions = []
        for key, (best, worst) in bounds.items():
            weight = Fraction(weights[key], total)
            gap = _gap(cafe[key], best, worst)
            contributions.append(dict(
                key=key, value=cafe[key], best=best, worst=worst,
                weight=weight, gap=gap, loss=weight * gap,
            ))
        losses = [item["loss"] for item in contributions]
        rows.append(dict(cafe, s=sum(losses), r=max(losses), contributions=contributions))

    # 3. Сводная оценка Q.
    s_min, s_max = min(row["s"] for row in rows), max(row["s"] for row in rows)
    r_min, r_max = min(row["r"] for row in rows), max(row["r"] for row in rows)
    for row in rows:
        row["q"] = (
            v * _gap(row["s"], s_min, s_max)
            + (1 - v) * _gap(row["r"], r_min, r_max)
        )

    # 4. Равные оценки делят место (1, 1, 3).
    for key in ("s", "r", "q"):
        places = {}
        for place, row in enumerate(sorted(rows, key=lambda x: x[key]), 1):
            row["rank_" + key] = places.setdefault(row[key], place)

    # 5. При равном Q для проверки C2 ставим первым лидера по S или R.
    def stable(row):
        return row["s"] == s_min or row["r"] == r_min

    rows.sort(key=lambda row: (row["q"], not stable(row)))
    first, second = rows[0]["q"], rows[1]["q"]
    dq = Fraction(1, len(rows) - 1)
    delta = second - first
    c1, c2 = delta >= dq, stable(rows[0])

    for row in rows:
        if not c1:
            row["selected"] = row["q"] - first < dq
        elif not c2:
            row["selected"] = row["q"] <= second  # Включая ничью на втором месте.
        else:
            row["selected"] = row["q"] == first

        # Переход к числам для JSON только после точных сравнений.
        for item in row["contributions"]:
            item["is_max"] = row["r"] > 0 and item["loss"] == row["r"]
            for key in ("weight", "gap", "loss"):
                item[key] = float(item[key])
        for key in ("s", "r", "q"):
            row[key] = float(row[key])

    return dict(
        rows=rows, c1=c1, c2=c2, dq=float(dq), delta=float(delta), v=float(v),
        s_min=float(s_min), s_max=float(s_max), r_min=float(r_min), r_max=float(r_max),
    )
