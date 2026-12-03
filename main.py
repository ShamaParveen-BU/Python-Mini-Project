"""
Campus Lost & Found System
Team: Pythaconda | Course: 2026CSAE100
A menu-driven Python application using CSV files for persistent storage.

Run:
    python src/main.py

The application creates data/lost_items.csv, data/found_items.csv and
data/claims.csv automatically when first run.
"""
import csv
import os
import re
from datetime import date, datetime
from difflib import SequenceMatcher
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
LOST_FILE = DATA_DIR / "lost_items.csv"
FOUND_FILE = DATA_DIR / "found_items.csv"
CLAIMS_FILE = DATA_DIR / "claims.csv"

ITEM_FIELDS = [
    "item_id", "item_name", "category", "description", "location",
    "report_date", "contact", "status"
]
CLAIM_FIELDS = ["claim_id", "lost_item_id", "found_item_id", "claimant",
                "claim_date", "notes", "status"]

CATEGORIES = (
    "Electronics", "Documents", "Accessories", "Books", "Clothing",
    "Keys", "Bags", "Stationery", "Other"
)
STATUSES = ("Lost", "Found", "Matched", "Claimed", "Closed")


def ensure_files():
    """Create the data directory and CSV files with headers if missing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for path, fields in ((LOST_FILE, ITEM_FIELDS),
                         (FOUND_FILE, ITEM_FIELDS),
                         (CLAIMS_FILE, CLAIM_FIELDS)):
        if not path.exists():
            with path.open("w", newline="", encoding="utf-8") as file:
                csv.DictWriter(file, fieldnames=fields).writeheader()


def read_records(path):
    """Read CSV rows as dictionaries; return an empty list if no rows exist."""
    ensure_files()
    with path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def write_records(path, records, fields):
    """Rewrite a CSV file using the supplied records and field order."""
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)


def append_record(path, record, fields):
    """Append one dictionary record to a CSV file."""
    ensure_files()
    with path.open("a", newline="", encoding="utf-8") as file:
        csv.DictWriter(file, fieldnames=fields).writerow(record)


def next_id(path, prefix):
    """Generate the next sequential ID, e.g. L001 or F001."""
    records = read_records(path)
    numbers = []
    for record in records:
        match = re.fullmatch(rf"{prefix}(\d+)", record.get("item_id", ""))
        if match:
            numbers.append(int(match.group(1)))
    return f"{prefix}{max(numbers, default=0) + 1:03d}"


def clean_text(prompt, required=True):
    while True:
        value = input(prompt).strip()
        if value or not required:
            return value
        print("This field is required. Please try again.")


def choose_category():
    print("\nSelect category:")
    for number, category in enumerate(CATEGORIES, 1):
        print(f"{number}. {category}")
    while True:
        raw = input("Category number: ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(CATEGORIES):
            return CATEGORIES[int(raw) - 1]
        print("Invalid category. Enter a number from the list.")


def read_date(prompt, default_today=True):
    while True:
        raw = input(prompt).strip()
        if not raw and default_today:
            return date.today().isoformat()
        try:
            entered = datetime.strptime(raw, "%Y-%m-%d").date()
            if entered > date.today():
                print("Future dates are not allowed.")
                continue
            return entered.isoformat()
        except ValueError:
            print("Enter a valid date in YYYY-MM-DD format.")


def report_item(kind):
    is_lost = kind == "lost"
    path = LOST_FILE if is_lost else FOUND_FILE
    prefix = "L" if is_lost else "F"
    print(f"\n--- REPORT {'LOST' if is_lost else 'FOUND'} ITEM ---")
    record = {
        "item_id": next_id(path, prefix),
        "item_name": clean_text("Item name: "),
        "category": choose_category(),
        "description": clean_text("Description: ", required=False),
        "location": clean_text("Location: "),
        "report_date": read_date("Date (YYYY-MM-DD; blank=today): "),
        "contact": clean_text("Contact details (not publicly displayed): "),
        "status": "Lost" if is_lost else "Found",
    }
    append_record(path, record, ITEM_FIELDS)
    print(f"Report saved successfully. Generated ID: {record['item_id']}")
    return record


def is_active(record):
    return record.get("status", "") in ("Lost", "Found", "Matched")


def search_items():
    query = clean_text("Enter item name, category, location or keyword: ").casefold()
    results = []
    for kind, path in (("Lost", LOST_FILE), ("Found", FOUND_FILE)):
        for record in read_records(path):
            searchable = " ".join(record.get(key, "") for key in
                                   ("item_name", "category", "description", "location"))
            if is_active(record) and query in searchable.casefold():
                results.append((kind, record))
    display_items(results)


def display_items(items):
    if not items:
        print("No matching active records found.")
        return
    print(f"\n{'TYPE':<8} {'ID':<7} {'ITEM':<22} {'CATEGORY':<15} {'LOCATION':<18} {'STATUS'}")
    print("-" * 88)
    for kind, item in items:
        print(f"{kind:<8} {item['item_id']:<7} {item['item_name'][:21]:<22} "
              f"{item['category'][:14]:<15} {item['location'][:17]:<18} {item['status']}")


def view_active(kind):
    path = LOST_FILE if kind == "lost" else FOUND_FILE
    records = [(kind.title(), item) for item in read_records(path) if is_active(item)]
    display_items(records)


def normalized_words(text):
    return set(re.findall(r"[a-z0-9]+", text.casefold()))


def calculate_match(lost, found):
    """Return (score, reasons) using the documented transparent rule-based model."""
    score, reasons = 0, []
    if lost["category"].casefold() == found["category"].casefold():
        score += 25
        reasons.append("Same category")

    lost_name, found_name = lost["item_name"].casefold().strip(), found["item_name"].casefold().strip()
    similarity = SequenceMatcher(None, lost_name, found_name).ratio()
    if lost_name == found_name:
        score += 25
        reasons.append("Exact item name")
    elif similarity >= 0.65:
        score += 15
        reasons.append("Similar item name")

    if lost["location"].casefold().strip() == found["location"].casefold().strip():
        score += 20
        reasons.append("Same location")

    try:
        day_gap = abs((date.fromisoformat(lost["report_date"]) -
                       date.fromisoformat(found["report_date"])).days)
        date_points = 15 if day_gap == 0 else 10 if day_gap <= 3 else 5 if day_gap <= 7 else 0
        score += date_points
        if date_points:
            reasons.append(f"Dates within {day_gap} day(s)")
    except (ValueError, TypeError):
        pass

    common = normalized_words(lost.get("description", "")) & normalized_words(found.get("description", ""))
    common -= {"the", "and", "with", "for", "from", "this", "that", "item"}
    keyword_points = min(15, len(common) * 5)
    score += keyword_points
    if keyword_points:
        reasons.append("Common description keywords: " + ", ".join(sorted(common)))

    return min(score, 100), reasons


def match_level(score):
    if score >= 80:
        return "Very High"
    if score >= 60:
        return "High"
    if score >= 40:
        return "Medium"
    return "Low"


def find_matches():
    lost_records = [r for r in read_records(LOST_FILE) if r["status"] in ("Lost", "Matched")]
    found_records = [r for r in read_records(FOUND_FILE) if r["status"] in ("Found", "Matched")]
    if not lost_records or not found_records:
        print("Both lost and found active records are needed for matching.")
        return
    lost_id = input("Enter Lost Item ID (or ALL for all lost items): ").strip().upper()
    selected = lost_records if lost_id == "ALL" else [r for r in lost_records if r["item_id"] == lost_id]
    if not selected:
        print("Lost item ID not found.")
        return
    for lost in selected:
        candidates = []
        for found in found_records:
            score, reasons = calculate_match(lost, found)
            candidates.append((score, found, reasons))
        candidates.sort(key=lambda row: row[0], reverse=True)
        print(f"\nPotential matches for {lost['item_id']} - {lost['item_name']}")
        for rank, (score, found, reasons) in enumerate(candidates[:5], 1):
            print(f"Rank {rank}: {found['item_id']} | {found['item_name']} | "
                  f"Match Score: {score}% | {match_level(score)}")
            print("  Reasons: " + (", ".join(reasons) if reasons else "No matching attributes"))


def update_item_status(item_id, new_status):
    for path in (LOST_FILE, FOUND_FILE):
        records = read_records(path)
        for item in records:
            if item["item_id"] == item_id:
                item["status"] = new_status
                write_records(path, records, ITEM_FIELDS)
                return True
    return False


def claim_item():
    lost_id = clean_text("Lost Item ID: ").upper()
    found_id = clean_text("Found Item ID: ").upper()
    lost = next((r for r in read_records(LOST_FILE) if r["item_id"] == lost_id), None)
    found = next((r for r in read_records(FOUND_FILE) if r["item_id"] == found_id), None)
    if not lost or not found:
        print("One or both item IDs do not exist.")
        return
    if lost["status"] not in ("Lost", "Matched") or found["status"] not in ("Found", "Matched"):
        print("These records are not available for a new claim.")
        return
    claimant = clean_text("Claimant name: ")
    notes = clean_text("Verification notes: ", required=False)
    claims = read_records(CLAIMS_FILE)
    claim_id = f"C{len(claims) + 1:03d}"
    claim = {"claim_id": claim_id, "lost_item_id": lost_id, "found_item_id": found_id,
             "claimant": claimant, "claim_date": date.today().isoformat(),
             "notes": notes, "status": "Recorded"}
    append_record(CLAIMS_FILE, claim, CLAIM_FIELDS)
    update_item_status(lost_id, "Claimed")
    update_item_status(found_id, "Claimed")
    print(f"Claim {claim_id} recorded. Both item records marked Claimed.")


def change_status():
    item_id = clean_text("Item ID: ").upper()
    print("Allowed statuses:", ", ".join(STATUSES))
    new_status = clean_text("New status: ").title()
    if new_status not in STATUSES:
        print("Invalid status.")
    elif update_item_status(item_id, new_status):
        print(f"{item_id} updated to {new_status}.")
    else:
        print("Item ID not found.")


def show_claims():
    claims = read_records(CLAIMS_FILE)
    if not claims:
        print("No claim records found.")
        return
    for claim in claims:
        print(" | ".join(f"{key}: {value}" for key, value in claim.items()))


def show_statistics():
    lost = read_records(LOST_FILE)
    found = read_records(FOUND_FILE)
    claims = read_records(CLAIMS_FILE)
    all_items = lost + found
    active = [r for r in all_items if is_active(r)]
    claimed = [r for r in all_items if r["status"] == "Claimed"]
    categories = Counter(r["category"] for r in all_items)
    locations = Counter(r["location"] for r in all_items)
    print("\n========== CAMPUS LOST & FOUND STATISTICS ==========")
    print(f"Total lost reports: {len(lost)}")
    print(f"Total found reports: {len(found)}")
    print(f"Total claims: {len(claims)}")
    print(f"Items successfully claimed: {len(claimed)}")
    print(f"Currently active records: {len(active)}")
    print("\nItems by category:")
    for name, count in categories.most_common():
        print(f"  {name}: {count}")
    print("\nItems by location:")
    for name, count in locations.most_common():
        print(f"  {name}: {count}")
    total_reports = len(all_items)
    rate = (len(claims) / total_reports * 100) if total_reports else 0
    print(f"\nClaim-to-report ratio: {rate:.1f}%")


def display_menu():
    print("""
========== CAMPUS LOST & FOUND SYSTEM ==========
1. Report Lost Item
2. Report Found Item
3. Search Items
4. View Active Lost Items
5. View Active Found Items
6. Find Potential Matches
7. Claim an Item
8. Update Item Status
9. Generate Statistics
10. View Claim Records
11. Exit
""")


def main():
    ensure_files()
    actions = {
        "1": lambda: report_item("lost"),
        "2": lambda: report_item("found"),
        "3": search_items,
        "4": lambda: view_active("lost"),
        "5": lambda: view_active("found"),
        "6": find_matches,
        "7": claim_item,
        "8": change_status,
        "9": show_statistics,
        "10": show_claims,
    }
    while True:
        display_menu()
        choice = input("Enter your choice: ").strip()
        if choice == "11":
            print("Thank you for using Campus Lost & Found System.")
            break
        action = actions.get(choice)
        if action:
            try:
                action()
            except (OSError, csv.Error) as error:
                print(f"Storage error: {error}")
        else:
            print("Invalid choice. Enter a number from 1 to 11.")


if __name__ == "__main__":
    main()
