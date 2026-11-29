from django.urls import path

from . import views as v

app_name = "executive"
urlpatterns = [
    path("login/", v.login_view, name="login"),
    path("signup/", v.signup, name="signup"),
    path("team/requests/<int:pk>/", v.request_decide, name="request_decide"),
    path("logout/", v.logout_view, name="logout"),
    path("password/", v.password_view, name="password"),
    path("", v.overview, name="overview"),
    path("cases/", v.case_list, {"scope": "all"}, name="cases"),
    path("urgent/", v.case_list, {"scope": "urgent"}, name="urgent"),
    path("mine/", v.case_list, {"scope": "mine"}, name="mine"),
    path("cases/<str:reference>/", v.case_detail, name="case"),
    path("cases/<str:reference>/message/", v.case_message, name="case_message"),
    path("cases/<str:reference>/status/", v.case_status, name="case_status"),
    path("cases/<str:reference>/urgency/", v.case_urgency, name="case_urgency"),
    path("cases/<str:reference>/assign/", v.case_assign, name="case_assign"),
    path("evidence/<int:pk>/", v.evidence_file, name="evidence"),
    path("announcements/", v.announcements, name="announcements"),
    path("announcements/new/", v.announcement_edit, name="announcement_new"),
    path("announcements/<int:pk>/", v.announcement_edit, name="announcement_edit"),
    path("announcements/<int:pk>/delete/", v.announcement_delete, name="announcement_delete"),
    path("analytics/", v.analytics, name="analytics"),
    path("analytics/export.csv", v.analytics_export, name="analytics_export"),
    path("feedback/", v.feedback_list, name="feedback"),
    path("feedback/<int:pk>/review/", v.feedback_review, name="feedback_review"),
    path("team/", v.team, name="team"),
    path("team/<int:pk>/toggle/", v.team_toggle, name="team_toggle"),
    path("team/<int:pk>/reset/", v.team_reset, name="team_reset"),
    path("activity/", v.activity_log, name="activity"),
    path("pulse/", v.pulse, name="pulse"),
]
