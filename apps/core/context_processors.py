from .models import EmergencyContact, SiteSetting


def site(request):
    if request.path.startswith("/static/"):
        return {}
    u = request.user
    acct = None
    if u.is_authenticated:
        from apps.complaints.services import role_of
        acct = "exec" if role_of(u) else "student"
    return {
        "acct": acct,
        "site": SiteSetting.load(),
        "emergency_contacts": list(EmergencyContact.objects.filter(is_active=True)),
    }
