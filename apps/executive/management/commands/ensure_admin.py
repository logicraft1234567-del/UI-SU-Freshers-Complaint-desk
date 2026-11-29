import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.executive.models import ExecProfile


class Command(BaseCommand):
    help = (
        "Create the first administrator from BOOTSTRAP_ADMIN_USERNAME / BOOTSTRAP_ADMIN_PASSWORD. "
        "Safe to run on every deploy: does nothing if the variables are unset or the user already exists "
        "(an existing password is never overwritten). The admin must change the password at first sign-in."
    )

    def handle(self, *args, **options):
        username = os.environ.get("BOOTSTRAP_ADMIN_USERNAME", "").strip()
        password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "")
        if not username or not password:
            self.stdout.write("ensure_admin: BOOTSTRAP_ADMIN_* not set, skipping.")
            return
        User = get_user_model()
        if User.objects.filter(username=username).exists():
            self.stdout.write(f"ensure_admin: '{username}' already exists, leaving it unchanged.")
            return
        try:
            validate_password(password)
        except ValidationError as e:
            raise CommandError("BOOTSTRAP_ADMIN_PASSWORD is too weak: " + " ".join(e.messages))
        user = User(username=username, first_name="Admin", is_staff=True, is_superuser=True)
        user.set_password(password)
        user.save()
        ExecProfile.objects.create(user=user, role=ExecProfile.Role.ADMIN, title="Administrator", must_change_password=True)
        self.stdout.write(self.style.SUCCESS(f"ensure_admin: created administrator '{username}' (must change password at first sign-in)."))
