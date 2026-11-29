import getpass

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.executive.models import ExecProfile


class Command(BaseCommand):
    help = "Create the first administrator (or any executive) from the command line. There is no public registration."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--role", choices=[r for r, _ in ExecProfile.Role.choices], default="admin")
        parser.add_argument("--first-name", default="")
        parser.add_argument("--last-name", default="")
        parser.add_argument("--email", default="")
        parser.add_argument("--title", default="")

    def handle(self, *args, **o):
        User = get_user_model()
        if User.objects.filter(username=o["username"]).exists():
            raise CommandError("That username already exists.")
        pw = getpass.getpass("Password: ")
        if pw != getpass.getpass("Password (again): "):
            raise CommandError("Passwords didn't match.")
        user = User(username=o["username"], first_name=o["first_name"], last_name=o["last_name"], email=o["email"])
        user.set_password(pw)
        user.is_staff = o["role"] == "admin"
        user.is_superuser = o["role"] == "admin"
        user.save()
        ExecProfile.objects.create(user=user, role=o["role"], title=o["title"], must_change_password=False)
        self.stdout.write(self.style.SUCCESS(f"Created {o['role']} '{user.username}'."))
