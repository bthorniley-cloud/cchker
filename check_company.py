import requests
from requests.auth import HTTPBasicAuth

# ✅ Use your real Companies House API key
COMPANIES_HOUSE_API_KEY = "54783d8b-1a46-4518-8dd4-986de27589a6"


def normalise_company_number(raw: str) -> str:
    """
    Normalize UK company numbers:
    - Pads numeric-only numbers to 8 digits (e.g., 459637 → 00459637)
    - Preserves prefixes (e.g., SC12 → SC000012, NI5 → NI000005)
    - Converts to uppercase and strips spaces
    """
    raw = raw.strip().upper()
    if not raw:
        return ""

    prefix = "".join([c for c in raw if c.isalpha()])
    digits = "".join([c for c in raw if c.isdigit()])

    if not digits:
        return raw  # Unusual, non-numeric company code

    total_length = 8
    digits = digits.zfill(total_length - len(prefix))
    return f"{prefix}{digits}"


def get_company_info(company_number: str):
    """
    Call Companies House API and return basic info for a single company.
    Automatically normalises the company number before querying.
    """
    company_number = normalise_company_number(company_number)

    base_url = "https://api.companieshouse.gov.uk"
    url = f"{base_url}/company/{company_number}"

    auth = HTTPBasicAuth(COMPANIES_HOUSE_API_KEY, "")

    response = requests.get(url, auth=auth)

    if response.status_code == 404:
        print(f"Company {company_number} not found.")
        return None

    response.raise_for_status()

    data = response.json()

    company_name = data.get("company_name")
    status = data.get("company_status")
    address = data.get("registered_office_address", {})

    address_str = ", ".join(
        part for part in [
            address.get("address_line_1"),
            address.get("address_line_2"),
            address.get("locality"),
            address.get("postal_code")
        ] if part
    )

    result = {
        "company_number": company_number,
        "company_name": company_name,
        "status": status,
        "address": address_str,
        "date_of_creation": data.get("date_of_creation"),
        # ✅ Always use normalized number for the link
        "url": f"https://find-and-update.company-information.service.gov.uk/company/{company_number}",
    }

    return result


if __name__ == "__main__":
    test_company_number = input("Enter a company number: ").strip()

    if not COMPANIES_HOUSE_API_KEY or COMPANIES_HOUSE_API_KEY == "YOUR_API_KEY_HERE":
        print("ERROR: Please set your Companies House API key in the script.")
    else:
        info = get_company_info(test_company_number)
        if info:
            print("\nCompany info from Companies House:")
            print(f"  Number : {info['company_number']}")
            print(f"  Name   : {info['company_name']}")
            print(f"  Status : {info['status']}")
            print(f"  Address: {info['address']}")
            print(f"  URL    : {info['url']}")
        else:
            print("Company not found or invalid number.")
