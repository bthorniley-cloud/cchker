import csv
from tabulate import tabulate
from check_company import get_company_info, COMPANIES_HOUSE_API_KEY

# Make sure the API key exists
if not COMPANIES_HOUSE_API_KEY or COMPANIES_HOUSE_API_KEY == "YOUR_API_KEY_HERE":
    print("ERROR: Please set your Companies House API key in check_company.py")
    exit()

CSV_FILENAME = "companies.csv"

# ---------- Helper functions ----------

def classify_risk(status: str) -> str:
    """Return a risk level based on the Companies House status."""
    if not status:
        return "UNKNOWN"

    s = status.lower()

    if "dissolved" in s or "converted-closed" in s or "liquidation" in s:
        return "HIGH"

    if "administration" in s or "receivership" in s or "insolvency" in s:
        return "WARN"

    if s == "active":
        return "OK"

    return "UNKNOWN"


def colour_for_risk(risk: str, text: str) -> str:
    """Return terminal-coloured text for the Status column."""
    RESET = "\033[0m"
    if risk == "HIGH":
        colour = "\033[91m"   # red
    elif risk == "WARN":
        colour = "\033[93m"   # yellow
    elif risk == "OK":
        colour = "\033[92m"   # green
    else:
        colour = "\033[0m"
    return f"{colour}{text}{RESET}"


# ---------- Main Process ----------

results = []
csv_rows = []

# Read the CSV file
with open(CSV_FILENAME, newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)

    if "company_number" not in reader.fieldnames:
        print("ERROR: CSV must contain a 'company_number' column.")
        exit()

    for row in reader:
        company_number = row["company_number"].strip()
        print(f"Checking {company_number}...")
        info = get_company_info(company_number)
        results.append(info)

# ---------- Pretty Terminal Table ----------

table_rows = []

print("\n=== RESULTS ===")

for r in results:
    if r:
        status = r.get("status") or "Unknown"
        risk = classify_risk(status)
        coloured_status = colour_for_risk(risk, status)

        company_number = r.get("company_number", "")
        name = r.get("company_name") or ""
        address = r.get("address") or ""

        table_rows.append([company_number, name[:40], coloured_status, address])

        csv_rows.append({
            "company_number": company_number,
            "company_name": name,
            "status": status,
            "risk": risk,
            "address": address,
        })
    else:
        table_rows.append(["-", "Company not found", "-", "-"])
        csv_rows.append({
            "company_number": "",
            "company_name": "Company not found",
            "status": "",
            "risk": "UNKNOWN",
            "address": "",
        })

# Print table
print(
    tabulate(
        table_rows,
        headers=["Company #", "Name", "Status", "Address"],
        tablefmt="grid"
    )
)

# ---------- Save CSV ----------

OUTPUT_FILE = "results.csv"

with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["company_number", "company_name", "status", "risk", "address"])
    writer.writeheader()
    writer.writerows(csv_rows)

print(f"\nSaved detailed results to {OUTPUT_FILE}")
