import json
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import F
from django.dispatch import Signal, receiver
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .forms import CafeForm, PreferenceForm, SignupForm
from .models import Cafe, Selection
from .selection import KEYS, PRESETS, compare, example_cafes
from .vikor import CRITERIA, DEFAULT_V

selection_completed = Signal()


@receiver(selection_completed)
def record_selection(sender, owner, result, **kwargs):
    Selection.objects.create(owner=owner, snapshot=result)


def fingerprint(owner, result):
    # Не сохранять изменившийся каталог под видом уже просмотренного результата.
    content = json.dumps([owner.pk, result], sort_keys=True)
    return salted_hmac("lavanda.selection", content, algorithm="sha256").hexdigest()


def preferences(query, *, submitted=False):
    key = query.get("preset", "balance")
    fixed = next((p for p in PRESETS if p.key == key), None)
    data = {"v": str(DEFAULT_V), **query.dict(), "preset": key}
    if fixed:
        data.update(fixed.weights)
    if submitted:
        return PreferenceForm(data)
    return PreferenceForm(initial={**PRESETS[0].weights, **data})


def setup_page(request, form, demo):
    return render(request, "pick.html", {
        "demo": demo, "form": form,
        "empty": not demo and not Cafe.objects.filter(owner=request.user).exists(),
        "presets": PRESETS, "weight_sets": {p.key: p.weights for p in PRESETS},
        "sliders": [(c, form[c.key]) for c in CRITERIA],
    })


def present(result):
    for row in result["rows"]:
        for item, criterion in zip(row.get("contributions", []), CRITERIA):
            item["criterion"] = criterion
    leader = result["rows"][0]["contributions"] if result["recommended"] else []
    strengths = [c for c in leader if c["weight"] and c["best"] != c["worst"] and c["value"] == c["best"]]
    return {
        "result": result,
        "strengths": strengths,
        "tradeoffs": [c for c in leader if c["is_max"]],
        "criteria": CRITERIA,
        "weights": [(c, result["params"][c.key]) for c in CRITERIA],
    }


@login_required
@require_GET
def pick(request):
    return setup_page(request, preferences(request.GET), request.GET.get("demo") == "1")


@login_required
@require_http_methods(["GET", "POST"])
def selection_result(request):
    demo = request.GET.get("demo") == "1"
    if "preset" not in request.GET:
        return redirect("pick")
    form = preferences(request.GET, submitted=True)
    if not form.is_valid():
        return setup_page(request, form, demo)
    cafes = example_cafes() if demo else list(
        Cafe.objects.filter(owner=request.user).order_by("pk").values(
            "id", "name", "address", "available", "cover", *KEYS,
        )
    )
    result = compare(cafes, form.cleaned_data)
    result["source"] = "example" if demo else "catalog"
    if not result["recommended"]:
        result["outcome"] = (
            f"Подходит одна кофейня — {result['rows'][0]['name']}"
            if result["rows"] else "Нет подходящих кофеен"
        )
    token = fingerprint(request.user, result)
    if request.method == "POST":
        if constant_time_compare(token, request.POST.get("token", "")):
            selection_completed.send(sender=Selection, owner=request.user, result=result)
            messages.success(request, "Подбор сохранён в истории.")
            return redirect("history")
        messages.warning(request, "Данные изменились. Проверьте новый результат и сохраните ещё раз.")
    edit_url = reverse("pick") + "?" + request.GET.urlencode()
    return render(request, "result.html", {
        "demo": demo, "edit_url": edit_url, "token": token, **present(result),
    })


def signup(request):
    if request.user.is_authenticated:
        return redirect("catalog")
    form = SignupForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            user = form.save()
        except IntegrityError:
            form.add_error("username", "Этот логин уже занят. Выберите другой.")
        else:
            login(request, user)
            return redirect("catalog")
    return render(request, "account.html", {"form": form, "signup": True})


@login_required
@require_POST
def close_account(request):
    user = request.user
    if not user.check_password(request.POST.get("password", "")):
        messages.warning(request, "Неверный пароль. Аккаунт и данные сохранены.")
        return redirect("catalog")
    logout(request)
    user.delete()
    messages.success(request, "Аккаунт, каталог и история подборов удалены.")
    return redirect("pick")


@login_required
def catalog(request):
    cafes = Cafe.objects.filter(owner=request.user).order_by("name", "address")
    return render(request, "catalog.html", {"cafes": cafes})


@login_required
def edit_cafe(request, pk=None):
    cafe = get_object_or_404(Cafe, pk=pk, owner=request.user) if pk else None
    data = request.POST if request.method == "POST" else None
    form = CafeForm(data, owner=request.user, instance=cafe)
    if form.is_valid():
        try:
            form.save()
        except IntegrityError:
            form.add_error(None, "Такое название и адрес уже есть в каталоге.")
        else:
            messages.success(request, "Изменения сохранены." if pk else "Кофейня добавлена.")
            return redirect("catalog")
    return render(request, "editor.html", {
        "form": form, "cafe": cafe,
        "costs": [(c, form[c.key]) for c in CRITERIA if c.minimize],
        "scores": [form[c.key] for c in CRITERIA if not c.minimize],
    })


@login_required
@require_POST
def delete_cafe(request, pk):
    cafe = get_object_or_404(Cafe, pk=pk, owner=request.user)
    cafe.delete()
    messages.success(request, "Кофейня удалена из каталога.")
    return redirect("catalog")


@login_required
@require_POST
@transaction.atomic
def import_demo(request):
    owner = get_user_model().objects.select_for_update().get(pk=request.user.pk)
    if Cafe.objects.filter(owner=owner).exists():
        messages.info(request, "Пример можно добавить только в пустой каталог.")
        return redirect("catalog")
    Cafe.objects.bulk_create([Cafe(owner=owner, **row) for row in example_cafes()])
    messages.success(request, "В каталог добавлены десять вымышленных кофеен. Оценки можно изменить.")
    return redirect("pick")


@login_required
def history(request):
    records = Selection.objects.filter(owner=request.user).values(
        "id", "created_at", preset=F("snapshot__preset"), names=F("snapshot__recommended"),
        outcome=F("snapshot__outcome"),
    )
    page = Paginator(records, 12).get_page(request.GET.get("page"))
    return render(request, "history.html", {"page": page})


@login_required
def saved(request, pk):
    record = get_object_or_404(Selection, pk=pk, owner=request.user)
    result = record.snapshot
    params = {k: v for k, v in result["params"].items() if v is not None}
    # Ранее сценарий хранился только по названию.
    params.setdefault("preset", next((p.key for p in PRESETS if p.name == result["preset"]), "custom"))
    repeat = reverse("pick") + "?" + urlencode(params)
    return render(request, "result.html", {
        "record": record, "repeat": repeat, "demo": result.get("source") == "example", **present(result),
    })


@login_required
def guide(request):
    return render(request, "guide.html", {"criteria": CRITERIA})


def health(request):
    Cafe.objects.exists()
    return HttpResponse("ok", content_type="text/plain")
