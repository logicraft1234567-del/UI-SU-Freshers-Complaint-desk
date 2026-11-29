from django.urls import path

from . import account_views as a
from . import views

app_name = "complaints"
urlpatterns = [
    path("complaints/new/", views.submit, name="submit"),
    path("account/", a.account, name="account"),
    path("account/register/", a.register, name="register"),
    path("account/login/", a.student_login, name="login"),
    path("account/logout/", a.student_logout, name="logout"),
    path("account/add/", a.add_by_code, name="account_add"),
    path("account/remove/<str:reference>/", a.remove_from_account, name="account_remove"),
    path("account/delete/", a.delete_account, name="account_delete"),
    path("track/", views.track, name="track"),
    path("track/<str:reference>/", views.detail, name="detail"),
    path("track/<str:reference>/reply/", views.follow_up, name="follow_up"),
]
