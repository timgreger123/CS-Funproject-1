# BEGIN AI-GENERATED CODE [AI-05]
# Initial version (24 November 2026): OpenAI ChatGPT [Large language model].
# https://chatgpt.com/
# Latest revision (1 December 2026): Anthropic Claude [Large language model].
# https://claude.ai/
# Scope: The entire diesel_engine.py module, including CSV loading,
# budget and scenario calculations, and saved-plan management with SQLite.

"""Budget arithmetic, CSV reading and SQLite plans.

The functions use the loops, dictionaries, pandas and SQL from the course.
There is no Streamlit code here: the same functions can be used in a notebook.
"""

from pathlib import Path
import sqlite3

import pandas as pd


# Build the paths from the folder containing this Python file. The app can
# then find its data even when it is launched from another working directory.
FOLDER = Path(__file__).resolve().parent
HISTORY_FILE = FOLDER / "data" / "diesel_history.csv"
SWISS_HISTORY_FILE = FOLDER / "data" / "diesel_history_ch.csv"
DATABASE_FILE = FOLDER / "data" / "student_plans.sqlite"

# Use country codes to identify records and full names in the interface.
COUNTRIES = {
    "AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "HR": "Croatia",
    "CY": "Cyprus", "CZ": "Czechia", "DK": "Denmark", "EE": "Estonia",
    "FI": "Finland", "FR": "France", "DE": "Germany", "GR": "Greece",
    "HU": "Hungary", "IE": "Ireland", "IT": "Italy", "LV": "Latvia",
    "LT": "Lithuania", "LU": "Luxembourg", "MT": "Malta",
    "NL": "Netherlands", "PL": "Poland", "PT": "Portugal", "RO": "Romania",
    "SK": "Slovakia", "SI": "Slovenia", "ES": "Spain", "SE": "Sweden",
    "CH": "Switzerland",
}


def country_currency(country):
    """Return CHF for Switzerland and EUR for the EU countries."""
    return "CHF" if country == "CH" else "EUR"


def load_history(country, filename=None):
    """Read the CSV, select one country and sort its observations by date."""
    # Read the local price file prepared by refresh_data.py. Switzerland
    # has its own file with monthly CHF prices. The EU file uses weekly EUR prices.
    if filename is None:
        filename = SWISS_HISTORY_FILE if country == "CH" else HISTORY_FILE
    history = pd.read_csv(filename)
    # Keep only the selected country's rows and make a copy before editing them.
    history = history[history["country"] == country].copy()
    # Convert the CSV date strings to dates for plotting and price modelling.
    # Sort oldest to newest so app.py can take the last row as the latest price.
    history["date"] = pd.to_datetime(history["date"])
    history = history.sort_values("date").reset_index(drop=True)
    if history.empty:
        raise ValueError("There are no observations for this country.")
    return history


def budget_price(pump_price, exclude_vat, vat_rate):
    """Convert a tax-inclusive benchmark to the selected budget basis."""
    if exclude_vat:
        return pump_price / (1 + vat_rate / 100)
    return pump_price


def calculate_budget(litres, price, revenue, other_costs):
    """Return the four budget results in a dictionary."""
    if litres < 0 or price < 0 or revenue < 0 or other_costs < 0:
        raise ValueError("Budget inputs cannot be negative.")

    # Litres per month multiplied by the price per litre gives the monthly cost.
    fuel_cost = litres * price
    profit = revenue - other_costs - fuel_cost

    # The operating margin expresses the result as a percentage of revenue.
    # With zero revenue, the division is undefined.
    if revenue > 0:
        margin = profit / revenue * 100
    else:
        margin = None

    # Break-even is the diesel price at which the operating result is zero.
    # Divide the amount left after other costs by the monthly litres used.
    if litres > 0:
        break_even = (revenue - other_costs) / litres
    else:
        break_even = None

    return {"fuel_cost": fuel_cost, "profit": profit,
            "margin": margin, "break_even": break_even}


def scenario_table(litres, price, revenue, other_costs, custom_shock, currency="EUR"):
    """Change only the diesel price; hold the other business inputs constant."""
    if custom_shock < -100:
        raise ValueError("A price cannot fall by more than 100%.")
    # Use the current plan to measure the extra diesel cost in each scenario.
    base = calculate_budget(litres, price, revenue, other_costs)
    names = ["Current plan", "Price +10%", "Price +30%", "Custom scenario"]
    shocks = [0, 10, 30, custom_shock]
    rows = []
    # Each label matches the percentage change at the same position in shocks.
    for i in range(len(shocks)):
        new_price = price * (1 + shocks[i] / 100)
        result = calculate_budget(litres, new_price, revenue, other_costs)
        rows.append({
            "Scenario": names[i],
            "Price change (%)": shocks[i],
            f"Diesel price ({currency}/L)": new_price,
            f"Diesel cost ({currency})": result["fuel_cost"],
            f"Extra diesel cost ({currency})": result["fuel_cost"] - base["fuel_cost"],
            f"Operating result ({currency})": result["profit"],
            "Operating margin (%)": result["margin"],
        })
    # Turn the list of dictionaries into a table for display and CSV export.
    return pd.DataFrame(rows)


def initialize_database(filename=DATABASE_FILE):
    """Create one table if this is the first run."""
    connection = sqlite3.connect(filename)

    # Each plan gets an automatic ID and a creation timestamp. The IF NOT
    # EXISTS clause lets app.py call this function again without clearing data.
    connection.execute("""
        CREATE TABLE IF NOT EXISTS saved_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            country TEXT NOT NULL,
            litres REAL NOT NULL,
            price REAL NOT NULL,
            revenue REAL NOT NULL,
            other_costs REAL NOT NULL,
            exclude_vat INTEGER NOT NULL,
            vat_rate REAL NOT NULL,
            shock REAL NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    connection.commit()
    connection.close()


def save_plan(name, inputs, filename=DATABASE_FILE):
    """Store the actual planning price, including any manual adjustment."""
    # Trim spaces before checking whether the plan name is valid.
    name = name.strip()
    if name == "" or len(name) > 100:
        raise ValueError("Enter a plan name with 1 to 100 characters.")

    connection = sqlite3.connect(filename)
    # The values below are passed separately from the SQL command and fill
    # the ? placeholders in order. Store the VAT checkbox as 0 or 1.
    connection.execute("""
        INSERT INTO saved_plans
        (name, country, litres, price, revenue, other_costs,
         exclude_vat, vat_rate, shock)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (name, inputs["country"], inputs["litres"], inputs["price"],
          inputs["revenue"], inputs["other_costs"], int(inputs["exclude_vat"]),
          inputs["vat_rate"], inputs["shock"]))
    # Commit the insert so the plan is available the next time the app loads it.
    connection.commit()
    connection.close()


def delete_plan(plan_id, filename=DATABASE_FILE):
    """Delete the saved plan with this ID."""
    connection = sqlite3.connect(filename)
    # The ? placeholder is filled with the ID, as in save_plan above.
    connection.execute("DELETE FROM saved_plans WHERE id = ?", (plan_id,))
    connection.commit()
    connection.close()


def load_plans(filename=DATABASE_FILE):
    """Read all saved plans into a table, newest first."""
    connection = sqlite3.connect(filename)
    plans = pd.read_sql("SELECT * FROM saved_plans ORDER BY id DESC", connection)
    connection.close()
    return plans

# END AI-GENERATED CODE [AI-05]
