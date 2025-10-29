from db import get_db_connection
import psycopg2.extras
from tabulate import tabulate

def format_hyperlink(text, url):
    return f"\033]8;;{url}\033\\{text}\033]8;;\033\\"

def _get_all_events_for_display(conn):
    """Helper function to fetch all events with their dates for tabulate."""
    sql = """
    SELECT 
        e.id, 
        e.name, 
        e.conducted_by, 
        e.objective, 
        e.language, 
        e.location_text, 
        e.location_map_link,
        e.amount,
        e.prize,
        e.provider_username,
        (SELECT array_agg(d.day) FROM event_dates d WHERE d.event_id = e.id) as days
    FROM events e
    """
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql)
        return cur.fetchall()

def user_menu(user):
    while True:
        print("\n--- User Menu ---")
        print("1. View Events")
        print("2. Register for Event")
        print("3. My Registrations")
        print("4. Logout")
        choice = input("Choose option: ")

        try:
            # ----------------- OPTION 1 -----------------
            if choice == "1":
                print("\n--- All Available Events ---")
                events = []
                with get_db_connection() as conn:
                    events = _get_all_events_for_display(conn)
                
                if not events:
                    print("No events to display.")
                else:
                    headers = [
                        "Name", "Date(s)", "Conducted By", "Objective", "Language", "Location",
                        "Fee (₹)", "Prize (₹)", "Provider"
                    ]
                    table_data = []
                    for event in events:
                        date_str = ", ".join([str(d) for d in event.get('days') or []])
                        loc_text = event.get("location_text", "N/A")
                        map_link = event.get("location_map_link")
                        if map_link:
                            loc_text += f" ({format_hyperlink('click here to open in Google Maps', map_link)})"

                        table_data.append([
                            event.get('name', 'N/A'),
                            date_str,
                            event.get('conducted_by', 'N/A'),
                            event.get('objective', 'N/A'),
                            event.get('language', 'N/A'),
                            loc_text,
                            event.get('amount', 0),
                            event.get('prize', 0),
                            event.get('provider_username', 'N/A')
                        ])
                    print(tabulate(table_data, headers=headers, tablefmt="grid"))

            # ----------------- OPTION 2 -----------------
            elif choice == "2":
                all_events = []
                with get_db_connection() as conn:
                    all_events = _get_all_events_for_display(conn)

                if not all_events:
                    print("No events found to register for.")
                    continue

                print("\n--- All Available Events ---")
                # (Same tabulate display logic as Choice 1)
                headers = [ "Name", "Date(s)", "Conducted By", "Fee (₹)", "Provider" ]
                table_data = []
                for event in all_events:
                    date_str = ", ".join([str(d) for d in event.get('days') or []])
                    table_data.append([
                        event.get('name', 'N/A'),
                        date_str,
                        event.get('conducted_by', 'N/A'),
                        event.get('amount', 0),
                        event.get('provider_username', 'N/A')
                    ])
                print(tabulate(table_data, headers=headers, tablefmt="grid"))

                # ---------- Event Name ----------
                event = None
                while True:
                    name = input("Enter the full Event Name to register: ").strip()
                    if not name:
                        choice2 = input("Event name cannot be empty. Retry? (y/n): ").lower()
                        if choice2 != 'y':
                            print("Registration cancelled.")
                            break
                        continue

                    # Find the event locally first
                    event = next((e for e in all_events if e['name'] == name), None)
                    if not event:
                        print("Event not found. Please use the exact name from the table.")
                        continue
                    break
                else:
                    continue  # cancelled

                # Fetch full date details for the selected event
                dates = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT * FROM event_dates WHERE event_id = %s", (event['id'],))
                        dates = cur.fetchall()

                amount = event['amount']
                print(f"\n--- Confirm Registration for: {event['name']} ---")
                date_strings = [f"{d['day']} ({d['from_time']} to {d['to_time']})" for d in dates]
                print(f"Date(s): {', '.join(date_strings) or 'N/A'}")
                print(f"Conducted By: {event.get('conducted_by', 'N/A')}")
                print(f"Objective: {event.get('objective', 'N/A')}")
                print(f"Language: {event['language']}")
                loc_text = event.get("location_text", "N/A")
                map_link = event.get("location_map_link")
                if map_link:
                    loc_text += f" ({format_hyperlink('click here to open in Google Maps', map_link)})"
                print(f"Location: {loc_text}")
                print(f"Prize: ₹{event['prize']}")
                print(f"Registration Fee: ₹{event['amount']}")

                # ---------- Contact ----------
                contact_raw = ""
                contact_display = ""
                while True:
                    contact_raw = input("Enter your Contact (10-digit Phone or Email): ").strip()
                    if not contact_raw:
                        choice2 = input("Contact cannot be empty. Retry? (y/n): ").lower()
                        if choice2 != 'y':
                            print("Registration cancelled.")
                            break
                        continue
                    if "@" in contact_raw:
                        contact_display = format_hyperlink(contact_raw, f"mailto:{contact_raw}")
                        break
                    elif contact_raw.isdigit() and len(contact_raw) == 10:
                        contact_display = format_hyperlink(contact_raw, f"tel:{contact_raw}")
                        break
                    else:
                        print("Invalid contact. Enter a valid email or 10-digit phone number.")
                else:
                    continue # cancelled

                # ---------- Payment ----------
                while True:
                    amount_paid_str = input(f"\nEnter amount to pay (₹{amount}) or 'c' to cancel: ").strip()
                    if not amount_paid_str:
                        choice2 = input("Amount cannot be empty. Retry? (y/n): ").lower()
                        if choice2 != 'y':
                            print("Registration cancelled.")
                            break
                        continue
                    if amount_paid_str.lower() == 'c':
                        print("Registration cancelled.")
                        break
                    try:
                        amount_paid = float(amount_paid_str)
                    except ValueError:
                        print("Invalid amount. Please enter a number.")
                        continue

                    if amount_paid < amount:
                        print("Insufficient payment. Please pay the full amount.")
                        continue
                    elif amount_paid > amount:
                        print(f"You've paid more than the required amount. Your change is ₹{amount_paid - amount}. Proceeding...")

                    # Confirm registration
                    confirm = input("Confirm registration? (y/n): ").strip().lower()
                    if not confirm:
                        choice2 = input("Confirmation cannot be empty. Retry? (y/n): ").lower()
                        if choice2 != 'y':
                            print("Registration cancelled.")
                            break
                        continue

                    if confirm == 'y':
                        sql = """
                        INSERT INTO registrations (user_username, event_name, paid, contact)
                        VALUES (%s, %s, %s, %s)
                        """
                        with get_db_connection() as conn:
                            with conn.cursor() as cur:
                                cur.execute(sql, (
                                    user['username'], 
                                    event['name'], 
                                    amount, 
                                    contact_raw # Store the raw contact, not the hyperlink
                                ))
                        print("Registered successfully!")
                        break
                    else:
                        print("Confirmation denied. You can try the payment again or cancel by entering 'c'.")


            # ----------------- OPTION 3 -----------------
            elif choice == "3":
                regs = []
                with get_db_connection() as conn:
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                        cur.execute("SELECT * FROM registrations WHERE user_username = %s", (user['username'],))
                        regs = cur.fetchall()

                if not regs:
                    print("You have no registrations.")
                else:
                    print("\n--- Your Registrations ---")
                    
                    headers = [
                        "Name", "Date(s)", "Conducted By", "Location", "Amount Paid (₹)", "Contact"
                    ]
                    table_data = []
                    
                    with get_db_connection() as conn:
                        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as event_cur:
                            for reg in regs:
                                event_cur.execute("SELECT * FROM events WHERE name = %s", (reg['event_name'],))
                                event = event_cur.fetchone()
                                
                                event_dates = []
                                with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as date_cur:
                                    date_cur.execute("SELECT day FROM event_dates WHERE event_id = %s", (event['id'],))
                                    event_dates = date_cur.fetchall()
                                
                                if event:
                                    date_str = ", ".join([str(d['day']) for d in event_dates])
                                    loc_text = event.get("location_text", "N/A")
                                    map_link = event.get("location_map_link")
                                    if map_link:
                                        loc_text += f" ({format_hyperlink('click here to open in Google Maps', map_link)})"
                                    
                                    table_data.append([
                                        event.get('name', 'N/A'),
                                        date_str,
                                        event.get('conducted_by', 'N/A'),
                                        loc_text,
                                        reg.get('paid', 0),
                                        format_hyperlink(reg.get('contact', 'N/A'), f"mailto:{reg.get('contact')}") if "@" in reg.get('contact', '') else reg.get('contact', 'N/A')
                                    ])
                    
                    print(tabulate(table_data, headers=headers, tablefmt="grid"))

            # ----------------- OPTION 4 -----------------
            elif choice == "4":
                break

            else:
                print("Invalid choice. Please try again.")

        except (psycopg2.Error, Exception) as e:
            print(f"An error occurred: {e}")