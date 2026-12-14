from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path("", views.pick, name="pick"),
    path("result/", views.selection_result, name="selection_result"),
    path("guide/", views.guide, name="guide"),
    path("login/", LoginView.as_view(
        template_name="account.html", authentication_form=LoginForm,
    ), name="login"),
    path("signup/", views.signup, name="signup"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("account/close/", views.close_account, name="close_account"),
    path("cafes/", views.catalog, name="catalog"),
    path("cafes/new/", views.edit_cafe, name="cafe_new"),
    path("cafes/import/", views.import_demo, name="import_demo"),
    path("cafes/<int:pk>/edit/", views.edit_cafe, name="cafe_edit"),
    path("cafes/<int:pk>/delete/", views.delete_cafe, name="cafe_delete"),
    path("history/", views.history, name="history"),
    path("history/<int:pk>/", views.saved, name="saved"),
    path("health/", views.health),
]
