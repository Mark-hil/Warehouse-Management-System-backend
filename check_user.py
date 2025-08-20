import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
django.setup()

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password

User = get_user_model()

def check_user(username, password):
    try:
        user = User.objects.get(username=username)
        print(f"User found: {user.username}")
        print(f"Is active: {user.is_active}")
        print(f"Is staff: {user.is_staff}")
        print(f"Is superuser: {user.is_superuser}")
        print(f"Password matches: {check_password(password, user.password)}")
        return True
    except User.DoesNotExist:
        print(f"User {username} does not exist")
        return False

if __name__ == "__main__":
    username = input("Enter username: ")
    password = input("Enter password: ")
    check_user(username, password)
