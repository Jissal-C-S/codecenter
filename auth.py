import os
import shutil
from tkinter import Tk, filedialog
import getpass
import re
from db import get_db_connection
import psycopg2.extras

ADMIN_USERNAME = "jissal"
ADMIN_PASSWORD = "jissal123"

def login():
    while True:
        print("\n--- Login ---")
        print("1. Admin Login")
        print("2. User Login")
        print("3. Provider Login")
        print("4. Back")

        choice = input("Choose login type: ")

        # Admin login
        if choice == "1":
            username = input("Enter admin username: ")
            password = getpass.getpass("Enter admin password: ")

            if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
                print("Welcome Admin!")
                return {"username": ADMIN_USERNAME, "role": "admin"}
            else:
                print("Invalid admin credentials.")
                continue

        # User / Provider login
        elif choice in ["2", "3"]:
            username = input("Enter username: ")
            password = getpass.getpass("Enter password: ")

            user = None
            sql = "SELECT * FROM users WHERE username = %s AND password = %s"
            
            try:
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute(sql, (username, password))
                        user = cur.fetchone() 
            except Exception as e:
                print(f"A database error occurred: {e}")
                continue

            if not user:
                print("Invalid username or password.")
                continue

            # Role check
            expected_role = "user" if choice == "2" else "provider"
            if user.get("role") != expected_role:
                print(f"This account is not registered as a {expected_role}.")
                continue

            # Approval check
            if user.get("status") != "approved":
                print("Your account is pending admin approval. Please wait.")
                continue

            print(f"Welcome {user['username']} ({user['role'].capitalize()})!")
            return user
        
        elif choice == "4":
            return

        else:
            print("Invalid choice.")
            return None
    
# ---- Register Menu ----
def register():
    while True:
        print("\n--- Register ---")
        print("1. Register as User")
        print("2. Register as Provider")
        print("3. Back")

        choice = input("Choose option: ")
        if not choice:
            print("Choice cannot be empty.")
            choice2 = input("Do you want to try again? (y/n): ").lower()
            if choice2 != "y":
                print("Redirecting...")
                return
            continue

        if choice == "1":
            register_user()
        elif choice == "2":
            register_provider()
        elif choice == "3":
            break
        else:
            print("Invalid choice.")   

def _register_common(role):
    """Common registration logic for user/provider."""
    
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:

                # ---------- Username ----------
                while True:
                    username = input("Choose username: ").strip()
                    if not username:
                        print("Username cannot be empty.")
                        choice = input("Do you want to try again? (y/n): ").lower()
                        if choice != "y":
                            print("Registration cancelled.")
                            return
                        continue
                    
                    cur.execute("SELECT 1 FROM users WHERE username = %s", (username,))
                    if cur.fetchone():
                        print("Username already exists.")
                        choice = input("Do you want to try again? (y/n): ").lower()
                        if choice != "y":
                            print("Registration cancelled.")
                            return
                        continue
                    break

                # ---------- Email ----------
                while True:
                    email = input("Enter your email: ").strip()
                    if not email:
                        print("Email cannot be empty.")
                        choice = input("Do you want to try again? (y/n): ").lower()
                        if choice != "y":
                            print("Registration cancelled.")
                            return
                        continue
                    if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
                        print("Invalid email format.")
                        choice = input("Do you want to try again? (y/n): ").lower()
                        if choice != "y":
                            print("Registration cancelled.")
                            return
                        continue
                    
                    cur.execute("SELECT 1 FROM users WHERE email = %s", (email,))
                    if cur.fetchone():
                        print("This email is already registered.")
                        choice = input("Do you want to try again? (y/n): ").lower()
                        if choice != "y":
                            print("Registration cancelled.")
                            return
                        continue
                    break

                # ---------- Password ----------
                while True:
                    password = getpass.getpass("Choose password (min 4 characters): ").strip()
                    if not password:
                        print("Password cannot be empty.")
                        choice = input("Do you want to try again? (y/n): ").lower()
                        if choice != "y":
                            print("Registration cancelled.")
                            return
                        continue
                    if len(password) < 4:
                        print("Password must be at least 4 characters long.")
                        choice = input("Do you want to try again? (y/n): ").lower()
                        if choice != "y":
                            print("Registration cancelled.")
                            return
                        continue
                    break

                user_data = {
                    "username": username,
                    "email": email,
                    "password": password,
                    "role": role,
                    "status": "pending"  # approval needed
                }

                # ---------- Image Upload (mandatory) ----------
                while True:
                    print("Please upload your profile screenshot file...")
                    root = Tk()
                    root.attributes('-topmost', True)
                    root.withdraw()
                    selected_image = filedialog.askopenfilename(
                        title="Select Image",
                        filetypes=[("Image Files", "*.jpg;*.jpeg;*.png;*.gif"), ("All Files", "*.*")]
                    )
                    root.destroy()

                    if not selected_image:
                        print("Image selection cannot be empty!")
                        choice = input("Do you want to try again? (y/n): ").lower()
                        if choice != "y":
                            print("Registration cancelled.")
                            return
                        continue
                    break

                # Create role-specific upload folder
                upload_folder = os.path.join("uploaded_ids", role + "s")  # users/ or providers/
                os.makedirs(upload_folder, exist_ok=True)

                filename = os.path.basename(selected_image)
                dest_path = os.path.join(upload_folder, filename)

                # Avoid overwriting existing files
                base, ext = os.path.splitext(filename)
                counter = 1
                while os.path.exists(dest_path):
                    filename = f"{base}_{counter}{ext}"
                    dest_path = os.path.join(upload_folder, filename)
                    counter += 1

                shutil.copy(selected_image, dest_path)
                user_data["id_image"] = dest_path

                # ---------- Insert ----------
                sql = """
                INSERT INTO users (username, email, password, role, status, id_image)
                VALUES (%s, %s, %s, %s, %s, %s)
                """
                cur.execute(sql, (
                    user_data['username'],
                    user_data['email'],
                    user_data['password'],
                    user_data['role'],
                    user_data['status'],
                    user_data['id_image']
                ))
                
                print(f"Registered as {role} successfully. Waiting for admin approval.")
    
    except Exception as e:
        print(f"An error occurred during registration: {e}")
        print("Registration cancelled.")


# ---- Wrappers ----
def register_user():
    _register_common("user")


def register_provider():
    _register_common("provider")