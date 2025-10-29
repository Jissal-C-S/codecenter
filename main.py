from auth import login, register
from admin import admin_menu
from provider import provider_menu
from user import user_menu

def main():
    while True:
        print("\n=== Code Corner ===")
        print("1. Login")
        print("2. Register")
        print("3. Exit")
        choice = input("Choose: ")

        if choice == "1":
            user = login()
            if user:
                role = user['role']
                if role == "admin":
                    admin_menu()
                elif role == "provider":
                    provider_menu(user)
                elif role == "user":
                    user_menu(user)

        elif choice == "2":
            register()

        elif choice == "3":
            break

if __name__ == "__main__":
    main()
