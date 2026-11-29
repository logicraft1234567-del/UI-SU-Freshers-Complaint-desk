from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.executive.models import ExecProfile


class Command(BaseCommand):
    help = "Create (or reset) administrator accounts admin1..adminN with a shared password. For local/LAN testing."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=4)
        parser.add_argument("--password", default="12345678")
        parser.add_argument("--password-env", help="Read the password from this environment variable instead.")

    def handle(self, *args, **o):
        import os
        if o.get("password_env"):
            o["password"] = os.environ.get(o["password_env"], "")
            if not o["password"]:
                self.stdout.write("No password in $%s; skipping admin seeding." % o["password_env"])
                return
        User = get_user_model()
        for i in range(1, o["count"] + 1):
            name = f"admin{i}"
            u, created = User.objects.get_or_create(username=name, defaults={"first_name": "Admin", "last_name": str(i)})
            u.set_password(o["password"])
            u.is_active = u.is_staff = u.is_superuser = True
            u.save()
            p, _ = ExecProfile.objects.get_or_create(user=u)
            p.role = ExecProfile.Role.ADMIN
            p.title = p.title or "Administrator"
            p.must_change_password = False
            p.save()
            self.stdout.write(f"{'Created' if created else 'Reset'} {name}")
