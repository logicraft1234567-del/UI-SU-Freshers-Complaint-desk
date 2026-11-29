from django.shortcuts import redirect
from django.urls import reverse


class ForcePasswordChangeMiddleware:
    """Executives given a temporary password must choose their own before doing anything else."""

    ALLOWED = ("/desk/password/", "/desk/logout/", "/static/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user and user.is_authenticated and not request.path.startswith(self.ALLOWED):
            profile = getattr(user, "exec_profile", None)
            if profile and profile.must_change_password and True:
                return redirect(reverse("executive:password"))
        return self.get_response(request)
