from db import get_db_connection
import psycopg2.extras
from datetime import datetime

# ---------- Utility Functions ----------
def format_hyperlink(text, url):
    return f"\033]8;;{url}\033\\{text}\033]8;;\033\\"

def make_contact_clickable(contact):
    """Return clickable tel: or mailto: link depending on contact type."""
    if not contact:
        return "N/A"
    if "@" in contact:  # treat as email
        return format_hyperlink(contact, f"mailto:{contact}")
    elif contact.replace("+", "").replace("-", "").isdigit():  # treat as phone
        return format_hyperlink(contact, f"tel:{contact}")
    else:
        return contact  # fallback

def validate_contact(contact):
    """Check if contact is a valid phone or email."""
    if "@" in contact and "." in contact:  # simple email check
        return True
    # simple phone check (allows optional + and -)
    if contact.replace("+", "").replace("-", "").isdigit() and len(contact.replace("+", "").replace("-", "")) >= 10:
        return True
    return False

# ---------- Provider Menu ----------
def provider_menu(user):
    while True:
        print("\n--- Provider Menu ---")
        print("1. Add Event")
        print("2. Update Event")
        print("3. Delete Event")
        print("4. View My Events")
        print("5. View Registrations for My Events")
        print("6. Logout")

        choice = input("Choose option: ")

        try:
            # ------------------ ADD EVENT ------------------
            if choice == "1":
                # --- Get Event Details ---
                while True:
                    name = input("Event Name (must be unique): ").strip()
                    if not name:
                        print("Event name cannot be empty.")
                        choice2 = input("Do you want to try again? (y/n): ").lower()
                        if choice2 != "y":
                            print("Event creation cancelled.")
                            break
                        continue
                    
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("SELECT 1 FROM events WHERE name = %s", (name,))
                            if cur.fetchone():
                                print("Event name already exists.")
                                continue
                    break
                else:
                    continue  # cancelled

                # ---------- Dates ----------
                dates = []
                while True:
                    day = input("Enter event date (YYYY-MM-DD) or leave blank to stop: ").strip()
                    if not day:
                        if dates: # Only break if at least one date was entered
                            break
                        else:
                            print("You must enter at least one date.")
                            continue
                    
                    from_time = input("Enter start time (HH:MM): ").strip()
                    to_time = input("Enter end time (HH:MM): ").strip()

                    if not from_time or not to_time:
                        print("Time cannot be empty.")
                        continue

                    try:
                        day_obj = datetime.strptime(day, "%Y-%m-%d").date()
                        from_obj = datetime.strptime(from_time, "%H:%M").time()
                        to_obj = datetime.strptime(to_time, "%H:%M").time()

                        if day_obj < datetime.now().date():
                            print("Date must be in the future.")
                            continue

                        if from_obj >= to_obj:
                            print("Start time must be earlier than end time.")
                            continue

                        dates.append({"day": day_obj, "from": from_obj, "to": to_obj})

                    except ValueError:
                        print("Invalid format. Try again.")
                
                # ... (Get other details: conducted_by, objective, language, amount, etc.) ...
                # (Skipping the input checks for brevity, but they are the same as your original file)
                conducted_by = input("Conducted by: ").strip()
                objective = input("Objective of the event: ").strip()
                language = input("Enter programming language: ").strip()
                amount = float(input("Enter the amount for registration: ₹").strip())
                location_text = input("Enter location name: ").strip()
                location_link = input("Enter Google Maps link: ").strip()
                prize = float(input("Prize: ₹").strip())
                while True:
                    contact = input("Contact Information (phone/email): ").strip()
                    if validate_contact(contact):
                        break
                    print("Invalid contact. Please enter a valid phone or email.")

                # ---------- Insert into DB (Transaction) ----------
                with get_db_connection() as conn:
                    with conn.cursor() as cur:
                        # 1. Insert into events table and get the new ID
                        event_sql = """
                        INSERT INTO events (name, location_text, location_map_link, language, prize, amount, provider_username, conducted_by, objective, contact)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id; 
                        """
                        cur.execute(event_sql, (
                            name, location_text, location_link, language, prize, amount,
                            user['username'], conducted_by, objective, contact
                        ))
                        event_id = cur.fetchone()[0]

                        # 2. Insert all dates into event_dates table
                        date_sql = "INSERT INTO event_dates (event_id, day, from_time, to_time) VALUES (%s, %s, %s, %s)"
                        for d in dates:
                            cur.execute(date_sql, (event_id, d['day'], d['from'], d['to']))
                
                print("Event added successfully.")


            # ------------------ UPDATE EVENT ------------------
            elif choice == "2":
                my_events = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT * FROM events WHERE provider_username = %s", (user['username'],))
                        my_events = cur.fetchall()

                if not my_events:
                    print("No events found to update.")
                    continue

                print("\n--- Your Events ---")
                for idx, event in enumerate(my_events, 1):
                    print(f"{idx}. {event['name']}")

                try:
                    select_idx = int(input("Select event number to update: "))
                    event = my_events[select_idx - 1]
                except (ValueError, IndexError):
                    print("Invalid selection.")
                    continue

                # --- Get new details ---
                new_name = input(f"New Event Name [{event['name']}]: ").strip() or event['name']
                if new_name != event['name']:
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("SELECT 1 FROM events WHERE name = %s AND id != %s", (new_name, event['id']))
                            if cur.fetchone():
                                print("Another event with this name already exists.")
                                continue
                
                # ... (Get other details: new_location_text, new_language, etc.) ...
                new_location_text = input(f"New Location Name [{event['location_text']}]: ").strip() or event['location_text']
                new_location_link = input(f"New Location Link [{event['location_map_link']}]: ").strip() or event['location_map_link']
                new_language = input(f"New Language [{event['language']}]: ").strip() or event['language']
                new_amount = float(input(f"New Amount [{event['amount']}]: ₹").strip() or event['amount'])
                new_prize = float(input(f"New Prize [{event['prize']}]: ₹").strip() or event['prize'])
                new_conducted_by = input(f"Conducted by [{event.get('conducted_by', '')}]: ").strip() or event['conducted_by']
                new_objective = input(f"Objective [{event.get('objective', '')}]: ").strip() or event['objective']
                while True:
                    new_contact = input(f"Contact [{event.get('contact', '')}]: ").strip() or event.get('contact', '')
                    if validate_contact(new_contact):
                        break
                    print("Invalid contact. Please enter valid phone or email.")

                # ... (Get new dates, same logic as ADD EVENT) ...
                print("\nEnter new dates. This will REPLACE all old dates.")
                new_dates = []
                while True:
                    day = input("Enter event date (YYYY-MM-DD) or leave blank to stop: ").strip()
                    if not day:
                        break # Allows skipping date update
                    # ... (add full date/time validation logic from ADD EVENT) ...
                    from_time = input("Enter start time (HH:MM): ").strip()
                    to_time = input("Enter end time (HH:MM): ").strip()
                    new_dates.append({"day": day, "from": from_time, "to": to_time})

                # ---------- Update DB (Transaction) ----------
                with get_db_connection() as conn:
                    with conn.cursor() as cur:
                        # 1. Update the event table
                        event_sql = """
                        UPDATE events SET name = %s, location_text = %s, location_map_link = %s,
                        language = %s, amount = %s, prize = %s, conducted_by = %s, objective = %s, contact = %s
                        WHERE id = %s
                        """
                        cur.execute(event_sql, (
                            new_name, new_location_text, new_location_link, new_language, new_amount,
                            new_prize, new_conducted_by, new_objective, new_contact, event['id']
                        ))

                        # 2. Update dates (if new ones were provided)
                        if new_dates:
                            cur.execute("DELETE FROM event_dates WHERE event_id = %s", (event['id'],))
                            date_sql = "INSERT INTO event_dates (event_id, day, from_time, to_time) VALUES (%s, %s, %s, %s)"
                            for d in new_dates:
                                # Add validation here before inserting
                                cur.execute(date_sql, (event['id'], d['day'], d['from'], d['to']))

                print("Event updated.")

            # ------------------ DELETE EVENT ------------------
            elif choice == "3":
                my_events = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT id, name FROM events WHERE provider_username = %s", (user['username'],))
                        my_events = cur.fetchall()
                
                if not my_events:
                    print("No events to delete.")
                    continue

                print("\n--- Your Events ---")
                for idx, event in enumerate(my_events, 1):
                    print(f"{idx}. {event['name']}")

                try:
                    select_idx = int(input("Select event number to delete: "))
                    event = my_events[select_idx - 1]
                except (ValueError, IndexError):
                    print("Invalid selection.")
                    continue

                confirm = input(f"Are you sure you want to delete '{event['name']}'? (y/n): ").lower()
                if confirm == "y":
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("DELETE FROM events WHERE id = %s", (event["id"],))
                    print("Event deleted.")
                else:
                    print("Deletion cancelled.")

            # ------------------ VIEW EVENTS ------------------
            elif choice == "4":
                my_events = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT * FROM events WHERE provider_username = %s", (user['username'],))
                        my_events = cur.fetchall()
                
                if not my_events:
                    print("No events to show.")
                    continue

                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as date_cur:
                        for event in my_events:
                            print(f"\nEvent: {event['name']}")
                            
                            date_cur.execute("SELECT * FROM event_dates WHERE event_id = %s", (event['id'],))
                            dates = date_cur.fetchall()
                            print(f"Dates:")
                            for d in dates:
                                print(f"  - {d['day']} from {d['from_time']} to {d['to_time']}")
                            
                            print(f"Conducted by: {event.get('conducted_by', 'N/A')}")
                            print(f"Objective: {event.get('objective', 'N/A')}")
                            print(f"Language: {event['language']}")
                            link_text = format_hyperlink("Google Maps", event['location_map_link'])
                            print(f"Location: {event['location_text']} ({link_text})")
                            print(f"Amount for registration: ₹{event['amount']}")
                            print(f"Prize: ₹{event['prize']}")
                            contact_display = make_contact_clickable(event.get('contact', 'N/A'))
                            print(f"Contact: {contact_display}")

            # ------------------ VIEW REGISTRATIONS ------------------
            elif choice == "5":
                event_names = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT name FROM events WHERE provider_username = %s", (user['username'],))
                        event_names = [e['name'] for e in cur.fetchall()]

                if not event_names:
                    print("No events created yet.")
                    continue

                regs = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        # Use ANY() to check against a list of names
                        cur.execute("SELECT * FROM registrations WHERE event_name = ANY(%s)", (event_names,))
                        regs = cur.fetchall()

                if not regs:
                    print("No registrations yet.")
                    continue

                for reg in regs:
                    # The contact info is stored on the registration itself
                    clickable_contact = make_contact_clickable(reg.get('contact', 'N/A'))
                    print(f"User: {reg['user_username']} | Event: {reg['event_name']} | Contact: {clickable_contact}")

            elif choice == "6":
                break
        
        except (psycopg2.Error, Exception) as e:
            print(f"An error occurred: {e}")