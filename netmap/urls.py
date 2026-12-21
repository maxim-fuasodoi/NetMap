# Корневые маршруты

from django.contrib.auth.views import LogoutView
from django.urls import include, path
from django.views.generic import RedirectView

from accounts.views import SignIn, login_key

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="maps:list", permanent=False)),
    path("accounts/login/", SignIn.as_view(), name="login"),
    path("accounts/key/", login_key, name="login-key"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("", include("maps.urls")),
]
