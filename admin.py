from db import get_db_connection
import psycopg2.extras
import json
import os
import platform
import subprocess
import webbrowser
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables from .env file
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

SENDER_EMAIL = os.getenv("APP_EMAIL")
SENDER_PASSWORD = os.getenv("APP_PASSWORD")

# ---------- EMAIL HANDLING WITH RETRY ----------

def safe_send_email(send_func, *args, **kwargs):
    try:
        send_func(*args, **kwargs)
        print("Email sent successfully.")
    except (smtplib.SMTPException, OSError, Exception) as e:
        print(f"Email failed: {e}")
        
        # Serialize args/kwargs to JSON to store in PostgreSQL
        args_json = json.dumps(args)
        kwargs_json = json.dumps(kwargs)
        sql = """
        INSERT INTO pending_emails (func, args_json, kwargs_json, created_at)
        VALUES (%s, %s, %s, %s)
        """
        try:
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (send_func.__name__, args_json, kwargs_json, datetime.utcnow()))
            print("Email saved to pending queue.")
        except Exception as db_e:
            print(f"CRITICAL: Failed to save pending email to queue: {db_e}")


def retry_pending_emails():
    pending = []
    try:
        with get_db_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SELECT * FROM pending_emails ORDER BY created_at")
                pending = cur.fetchall()
    except Exception as e:
        print(f"Could not fetch pending emails: {e}")
        return

    if not pending:
        return

    print("\n--- Retrying pending emails ---")
    for email in pending:
        try:
            # Deserialize args/kwargs from JSON
            args = json.loads(email["args_json"])
            kwargs = json.loads(email["kwargs_json"])

            if email["func"] == "send_approval_email":
                send_approval_email(*args, **kwargs)
            elif email["func"] == "send_rejection_email":
                send_rejection_email(*args, **kwargs)

            # If success, remove from queue
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM pending_emails WHERE id = %s", (email["id"],))
            print("Pending email sent and removed from queue.")
        
        except Exception as e:
            print(f"Retry failed for email ID {email['id']}: {e}")
            # keep in DB for next attempt


def send_rejection_email(receiver_email, username, reason, role):
    """Send rejection email with reason to user or provider."""
    if not receiver_email:
        print(f"No email found for {role} '{username}', skipping email.")
        return

    subject = f"Account Rejected - {role.capitalize()}"
    body = f"""
Hello {username},

We regret to inform you that your {role} account has been rejected.

Reason: {reason}

Best regards,
Admin Team
"""

    msg = MIMEMultipart()
    msg["From"] = SENDER_EMAIL
    msg["To"] = receiver_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.send_message(msg)

    print(f"Rejection email sent to {receiver_email}")


def send_approval_email(receiver_email, username, role):
    """Send approval email to user or provider."""
    if not receiver_email:
        print(f"No email found for {role} '{username}', skipping email.")
        return

    subject = f"Account Approved - {role.capitalize()}"
    body = f"""
Hello {username},

Good news! Your {role} account has been approved.

You can now log in and start using the system.

Best regards,
Admin Team
"""

    msg = MIMEMultipart()
    msg["From"] = SENDER_EMAIL
    msg["To"] = receiver_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.send_message(msg)

    print(f"Approval email sent to {receiver_email}")

# ---------- HELPERS ----------

def format_hyperlink(text, url):
    return f"\033]8;;{url}\033\\{text}\033]8;;\033\\"

def make_contact_clickable(contact):
    if not contact:
        return "N/A"
    if "@" in contact:
        return format_hyperlink(contact, f"mailto:{contact}")
    else:
        # Assuming other contacts are usernames or phones, which are not clickable in this context
        return contact

def open_image(file_path):
    try:
        abs_path = os.path.abspath(file_path)
        if platform.system() == "Windows":
            os.startfile(abs_path)
        elif platform.system() == "Darwin":
            subprocess.run(["open", abs_path])
        else:
            subprocess.run(["xdg-open", abs_path])
    except Exception as e:
        print(f"Could not open image: {e}")

def open_map_link(url):
    try:
        webbrowser.open(url)
    except Exception as e:
        print(f"Could not open map link: {e}")

# ---------- ADMIN MENU ----------

def admin_menu():
    # First thing: retry any unsent emails
    retry_pending_emails()

    while True:
        print("\n--- Admin Menu ---")
        print("1. View Users/Providers")
        print("2. View Events")
        print("3. Delete Event")
        print("4. Delete User/Provider")
        print("5. View Registrations")
        print("6. Accept/Reject User/Provider")
        print("7. View Rejected Users/Providers")
        print("8. Logout")

        choice = input("Select option: ")
        
        try:
            # ---------- VIEW USERS OR PROVIDERS ----------
            if choice == "1":
                entity = input("Do you want to view (u)sers or (p)roviders? ").lower()
                role_to_view = None
                if entity == "u":
                    role_to_view = "user"
                elif entity == "p":
                    role_to_view = "provider"
                else:
                    print("Invalid selection.")
                    continue

                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT username, email FROM users WHERE role = %s AND status = 'approved'", (role_to_view,))
                        users = cur.fetchall()
                
                if not users:
                    print(f"No {role_to_view}s found.")
                    continue
                
                print(f"\n--- {role_to_view.capitalize()}s ---")
                for u in users:
                    contact_display = make_contact_clickable(u.get("email", "N/A"))
                    print(f"Username: {u['username']} | Contact: {contact_display}")

            # ---------- VIEW EVENTS ----------
            elif choice == "2":
                events = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT * FROM events")
                        events = cur.fetchall()

                if not events:
                    print("No events available.")
                    continue

                print("\n--- Events ---")
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as date_cur:
                        for e in events:
                            print(f"\nEvent: {e['name']}")
                            
                            # Fetch dates for this event
                            date_cur.execute("SELECT * FROM event_dates WHERE event_id = %s", (e['id'],))
                            dates = date_cur.fetchall()
                            date_strings = [f"{d['day']} ({d['from_time']} to {d['to_time']})" for d in dates]
                            print(f"Dates: {', '.join(date_strings) or 'N/A'}")

                            print(f"Conducted by: {e.get('conducted_by', 'N/A')}")
                            print(f"Objective: {e.get('objective', 'N/A')}")
                            print(f"Language: {e['language']}")
                            print(f"Location: {e['location_text']}")
                            open_choice = input("Do you want to open this location in Google Maps? (y/n): ").lower()
                            if open_choice == "y":
                                open_map_link(e['location_map_link'])
                            print(f"Amount for registration: ₹{e['amount']}")
                            print(f"Prize: ₹{e['prize']}")
                            contact_display = make_contact_clickable(e.get('contact', 'N/A'))
                            print(f"Contact: {contact_display}")
                            print(f"Provider: {e['provider_username']}")

            # ---------- DELETE EVENT ----------
            elif choice == "3":
                while True:
                    events = []
                    with get_db_connection() as conn:
                        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                            cur.execute("SELECT id, name, provider_username FROM events")
                            events = cur.fetchall()

                    if not events:
                        print("No events to delete.")
                        break

                    print("\n--- Events ---")
                    for idx, e in enumerate(events, 1):
                        print(f"{idx}. {e['name']} | Provider: {e['provider_username']}")

                    try:
                        sel = int(input("Select event number to delete (0 to cancel): "))
                        if sel == 0:
                            print("Cancelled event deletion.")
                            break
                        event = events[sel - 1]
                    except (ValueError, IndexError):
                        print("Invalid selection.")
                        continue

                    confirm = input(f"Are you sure you want to delete '{event['name']}'? (y/n): ").lower()
                    if confirm == "y":
                        while True:
                            reason = input("Enter reason for deleting this event: ").strip()
                            if reason:
                                break
                            print("Reason cannot be blank. Please enter a valid reason.")
                        
                        # Fetch provider info *before* deleting
                        provider = None
                        with get_db_connection() as conn:
                            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                                cur.execute("SELECT email, username FROM users WHERE username = %s AND role = 'provider'", (event["provider_username"],))
                                provider = cur.fetchone()

                            # Delete event (dates are deleted by 'ON DELETE CASCADE')
                            with conn.cursor() as cur:
                                cur.execute("DELETE FROM events WHERE id = %s", (event["id"],))
                        
                        print("Event deleted.")

                        if provider and provider.get("email"):
                            safe_send_email(
                                send_rejection_email,
                                provider["email"],
                                provider["username"],
                                f"Your event '{event['name']}' was deleted by an admin. Reason: {reason}",
                                "provider"
                            )
                            print(f"Rejection email sent to provider '{provider['username']}'.")
                        else:
                            print("No valid provider email found, skipping email.")

                    else:
                        print("Deletion cancelled.")

                    again = input("Do you want to delete another event? (y/n): ").lower()
                    if again != "y":
                        break

            # ---------- DELETE USER OR PROVIDER ----------
            elif choice == "4":
                while True:
                    entity = input("Delete (u)ser, (p)rovider or (c)ancel? ").lower()
                    role_to_delete = None
                    if entity == "u":
                        role_to_delete = "user"
                    elif entity == "p":
                        role_to_delete = "provider"
                    elif entity == "c":
                        break
                    else:
                        print("Invalid selection.")
                        continue
                    
                    users = []
                    with get_db_connection() as conn:
                        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                            cur.execute("SELECT id, username, email FROM users WHERE role = %s", (role_to_delete,))
                            users = cur.fetchall()

                    if not users:
                        print(f"No {role_to_delete}s to delete.")
                        continue

                    print(f"\n--- {role_to_delete.capitalize()}s ---")
                    for idx, u in enumerate(users, 1):
                        print(f"{idx}. {u['username']}")

                    try:
                        sel = int(input(f"Select {role_to_delete} number to delete (0 to cancel): "))
                        if sel == 0:
                            print(f"Cancelled {role_to_delete} deletion.")
                            continue
                        user = users[sel - 1]
                    except (ValueError, IndexError):
                        print("Invalid selection.")
                        continue

                    confirm = input(f"Are you sure you want to delete {role_to_delete} '{user['username']}'? (y/n): ").lower()
                    if confirm == "y":
                        while True:
                            reason = input(f"Enter reason for deleting this {role_to_delete}: ").strip()
                            if reason:
                                break
                            print("Reason cannot be blank. Please enter a valid reason.")
                        
                        # We have the user's email *before* deleting
                        user_email = user.get("email")
                        username = user["username"]

                        with get_db_connection() as conn:
                            with conn.cursor() as cur:
                                cur.execute("DELETE FROM users WHERE id = %s", (user["id"],))
                        print(f"{role_to_delete.capitalize()} deleted.")

                        if user_email:
                            safe_send_email(
                                send_rejection_email,
                                user_email,
                                username,
                                f"Your account was deleted by an admin. Reason: {reason}",
                                role_to_delete
                            )
                            print(f"Rejection email sent to {role_to_delete} '{username}'.")
                        else:
                            print("No valid email found, skipping email.")
                    else:
                        print("Deletion cancelled.")

                    again = input("Do you want to delete another? (y/n): ").lower()
                    if again != "y":
                        break

            # ---------- VIEW REGISTRATIONS ----------
            elif choice == "5":
                regs = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT user_username, event_name, contact FROM registrations")
                        regs = cur.fetchall()
                
                if not regs:
                    print("No registrations yet.")
                    continue

                print("\n--- Registrations ---")
                for r in regs:
                    contact_display = make_contact_clickable(r.get('contact', 'N/A'))
                    print(f"User: {r['user_username']} | Event: {r['event_name']} | Contact: {contact_display}")


            # ---------- ACCEPT OR REJECT USERS/PROVIDERS ----------
            elif choice == "6":
                entity = input("Accept/Reject (u)ser or (p)rovider? ").lower()
                role_to_review = None
                if entity == "u":
                    role_to_review = "user"
                elif entity == "p":
                    role_to_review = "provider"
                else:
                    print("Invalid selection.")
                    continue

                pending = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT * FROM users WHERE role = %s AND status = 'pending'", (role_to_review,))
                        pending = cur.fetchall()

                if not pending:
                    print(f"No pending {role_to_review}s for approval.")
                    continue

                print(f"\n--- Pending {role_to_review.capitalize()}s ---")
                for idx, u in enumerate(pending, 1):
                    print(f"{idx}. {u['username']}")

                try:
                    sel = int(input(f"Select {role_to_review} number to act on: "))
                    user = pending[sel - 1]
                except (ValueError, IndexError):
                    print("Invalid selection.")
                    continue

                if "id_image" in user and user["id_image"]:
                    print(f"Image uploaded: {user['id_image']}")
                    open_choice = input("Do you want to open the photo? (y/n): ").lower()
                    if open_choice == "y":
                        open_image(user['id_image'])
                else:
                    print("No image found for this user.")

                action = input("Do you want to accept (a) or reject (r)? ").lower()
                if action == "a":
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("UPDATE users SET status = 'approved' WHERE id = %s", (user["id"],))

                    # Send approval email
                    safe_send_email(send_approval_email, user.get("email"), user["username"], role_to_review)
                    print(f"{role_to_review.capitalize()} '{user['username']}' approved.")

                elif action == "r":
                    reason = input("Enter rejection reason: ")

                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            # Store in rejected collection
                            if role_to_review == "user":
                                cur.execute("INSERT INTO rejected_users (username, email, reason) VALUES (%s, %s, %s)",
                                            (user['username'], user.get("email"), reason))
                            else:
                                cur.execute("INSERT INTO rejected_providers (username, email, reason) VALUES (%s, %s, %s)",
                                            (user['username'], user.get("email"), reason))
                            
                            # Delete from users table
                            cur.execute("DELETE FROM users WHERE id = %s", (user["id"],))

                    # Send rejection email
                    safe_send_email(send_rejection_email, user.get("email"), user["username"], reason, role_to_review)
                    print(f"{role_to_review.capitalize()} '{user['username']}' rejected.")

                else:
                    print("Invalid selection")

            # ---------- VIEW REJECTED USERS/PROVIDERS ----------
            elif choice == "7":
                entity = input("View rejected (u)ser or (p)rovider? ").lower()
                table_to_view = None
                if entity == "u":
                    table_to_view = "rejected_users"
                    entity_name = "Users"
                elif entity == "p":
                    table_to_view = "rejected_providers"
                    entity_name = "Providers"
                else:
                    print("Invalid selection.")
                    continue

                rejected = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        # Use psycopg2's 'AsIs' to safely format table name
                        from psycopg2.extensions import AsIs
                        cur.execute("SELECT * FROM %s", (AsIs(table_to_view),))
                        rejected = cur.fetchall()
                
                if not rejected:
                    if entity == "u":
                        print("No rejected user")
                    elif entity == "p":
                        print("No rejected provider")
                    continue
                
                print(f"\n--- Rejected {entity_name} ---")
                for u in rejected:
                    print(f"Username: {u['username']} | Reason: {u.get('reason', 'N/A')}")

            elif choice == "8":
                break

            else:
                print("Invalid choice.")
        
        except (psycopg2.Error, Exception) as e:
            print(f"An error occurred: {e}")
            # The 'with' block will automatically roll back any failed transaction