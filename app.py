# BEGIN AI-GENERATED CODE [AI-04]
# Initial version (24 November 2026): OpenAI ChatGPT [Large language model].
# https://chatgpt.com/
# Latest revision (1 December 2026): Anthropic Claude [Large language model].
# https://claude.ai/
# Scope: The entire app.py module, including the Streamlit interface,
# budget and forecast displays, charts, and saved-plan management.


from datetime import date  # today's date, to work out the age of the price data
import json  # JSON is a text format for storing named values

import matplotlib.pyplot as plt  # to create charts
from requests import RequestException  # errors when downloading the price history
import streamlit as st

# everything we need from our file diesel_engine.py
from diesel_engine import (
    COUNTRIES, FOLDER, budget_price, calculate_budget, country_currency, delete_plan,
    initialize_database, load_history, load_plans, save_plan, scenario_table,
)
from price_model import BASELINE, MONTH, WEEK, estimate_next_price  # from price_model.py
from refresh_data import SOURCE_PAGE, SWISS_SOURCE, SWISS_SOURCE_PAGE, refresh_history  # from refresh_data.py


CHART_SIZE = (7, 2.7)  # 7 inches wide and 2.7 inches tall
CHART_WIDTH = 680  # 680 pixels wide


# 1. Set up the page.
st.set_page_config(page_title="Diesel Budget Planner", layout="wide")  # browser-tab title and wide page layout
st.title("Diesel Budget Planner")  # title of our app
st.write("Plan a monthly fuel budget and see how a diesel-price change affects profit.")  # subtitle

# Draw the charts in the page's light or dark theme. Streamlit follows the
# system setting, but matplotlib would otherwise always use a white background.
dark_mode = st.context.theme.type == "dark"
plt.style.use("dark_background" if dark_mode else "default")
# "none" makes the background transparent, so the page colour shows through.
for setting in ["figure.facecolor", "axes.facecolor", "savefig.facecolor"]:
    plt.rcParams[setting] = "none"

# 2. Offer the saved plans as starting inputs (Lecture 7: SQLite).
initialize_database()  # our data is stored with SQLite
plans = load_plans()  # one plan equals one row of data
new_plan = {"id": 0, "country": "DE", "litres": 50000.0, "price": 1.9,  # dictionary of example inputs
            "revenue": 180000.0, "other_costs": 65000.0,
            "exclude_vat": False, "vat_rate": 0.0, "shock": 20.0}
plan_options = ["New plan"]  # our dropdown starts with "New plan"
saved_inputs = {}  # create an empty dictionary
for i in range(len(plans)):  # repeat the indented lines once for each saved plan
    row = plans.iloc[i]  # iloc selects a row by its numbered position
    label = f"#{row['id']} - {row['name']}"  # gives the row a label, e.g. "#3 - November fleet"
    plan_options.append(label)  # add the label to the list of dropdown choices
    saved_inputs[label] = row.to_dict()  # turn the saved row into a dictionary to retrieve its inputs later

selected_plan = st.sidebar.selectbox("Starting inputs", plan_options)  # the dropdown in the left sidebar
defaults = new_plan  # the example values are the starting values in the sidebar
if selected_plan != "New plan":  # != means "different from"
    defaults = saved_inputs[selected_plan]  # a saved plan provides its own inputs as starting values

# 3. Choose the reference country.

key = f"plan_{defaults['id']}"                        # A key identifies a widget. Each starting plan gets its own input widgets.
country_names = sorted(COUNTRIES.values())            # Streamlit handles their values; we do not write callbacks or session_state code.
country_name = st.sidebar.selectbox(                  #creats the country dropdown
    "Reference country", country_names,
    index=country_names.index(COUNTRIES[defaults["country"]]), key=key + "_country",
)
for code, name in COUNTRIES.items():
    if name == country_name:
        country = code

# Select betwen CHF or EUR ?
is_swiss = country == "CH"
currency = country_currency(country)
price_column = f"price_{currency.lower()}_per_litre"
period = "month" if is_swiss else "week"
date_format = "%b %Y" if is_swiss else "%d %b %Y"
publisher = "Swiss Federal Statistical Office" if is_swiss else "European Commission"

# Give EUR and CHF amounts separate widgets. A saved price belongs to its currency.
budget_key = f"{key}_{currency}"
same_currency = currency == country_currency(defaults["country"])
budget_defaults = defaults if same_currency else new_plan

# 4. Download the newest official prices on request
if st.sidebar.button("Refresh official history"):                       #Run the refresh instructions when button is clicked
    try:
        with st.spinner(f"Downloading the {publisher} workbook..."):                     #Shows a loading message to user while the indented download runs
            refreshed = refresh_history(country)                                         #function gives details about the refresh
        last_observation = date.fromisoformat(refreshed["last_observation"])             #Read the date returned by the refresh and convert its YYYY-MM-DD format into a Python date
        st.sidebar.success(f"Updated through {last_observation.strftime(date_format)}")   #green success message
    except (RequestException, OSError, ValueError) as error:                              #in case of error
        st.sidebar.error("Could not refresh the data. Try again later.")                   #error message
        st.sidebar.caption(str(error))                                                     #details abt the error

# 5. Read and filter the CSV with pandas (CSV is a text file that stores a table)
try:
    history = load_history(country)                                                     #Read the selected country's history
    if is_swiss:
        source, source_page = SWISS_SOURCE, SWISS_SOURCE_PAGE                           #imported Swiss publisher description and source website
    else:
        with open(FOLDER / "data" / "source_metadata.json", encoding="utf-8") as file:    #source_metadata.json are the Europe values
            metadata = json.load(file)                                                    #puts json into a dictionary called metadata
        source = metadata["source"]                                                       #source like European Commission
        source_page = metadata.get("source_page", SOURCE_PAGE)                            #Take the source website from the dictionary
except (OSError, ValueError) as error:                                                    #if we can’t load the diesel price data
    st.error("Keep the complete data folder next to app.py.")
    st.caption(str(error))
    st.stop()

latest_date = history["date"].iloc[-1]                                 #Take the last date in the history table
latest_pump_price = float(history[price_column].iloc[-1])              #Take the last price (from the correct EUR or CHF column)
price_description = "Monthly average" if is_swiss else "Published price"     
st.caption(f"{country_name} | Latest observation: {latest_date.strftime(date_format)} | "     #this is the subtitle below our title in the app
           f"{price_description}: {currency} {latest_pump_price:.3f}/L, including taxes")     
reference_end = latest_date.date()                                                            #with this we check how old our data is
max_age_days = 21                                                            #if data is older than 21 days, we'll get warning message
if is_swiss:
    reference_end = reference_end.replace(day=latest_date.days_in_month)
    max_age_days = 45                                                        #if data is older than 21 days, we'll get warning message
if (date.today() - reference_end).days > max_age_days:
    st.warning("The latest benchmark may be out of date. The estimate starts from the observation shown above.")      #warning message

     #we call the function from price_model.py to estimate the next price
try:
    interval = MONTH if is_swiss else WEEK                                            #we take a 1 month interval (swiss) and 1 week (EU) 
    forecast = estimate_next_price(history, interval, price_column)
except ValueError:
    forecast = None

# 7. User puts in revenue, litre etc...
st.sidebar.header("Monthly business inputs")                                                   #header
litres = st.sidebar.number_input(                                                              #input box for liters
    "Diesel use (litres/month)", min_value=0.0, value=float(defaults["litres"]),          #title for box and prevent negative values
    step=1000.0, key=key + "_litres",                                                   #we change values in 1000 litre steps
)
revenue = st.sidebar.number_input(                                                          #input box for revenue
    f"Revenue ({currency}/month)", min_value=0.0, value=float(budget_defaults["revenue"]),  #title of revenue box and prevent negatives values
    step=1000.0, key=budget_key + "_revenue",                                                #we move in 1000 steps 
)
other_costs = st.sidebar.number_input(                                                      #input box for other costs
    f"Other operating costs ({currency}/month)", min_value=0.0,                             #title of the box
    value=float(budget_defaults["other_costs"]), step=1000.0, key=budget_key + "_costs",    #we move in 1000 steps 
)
exclude_vat = st.sidebar.checkbox(                                                           #exclude VAT tickbox
    "Exclude recoverable diesel VAT", value=bool(budget_defaults["exclude_vat"]),            #bool() converts the saved value into True or False.
    key=budget_key + "_exclude_vat",                                                         #checkbox has its own key
)
vat_rate = st.sidebar.number_input(                                                         #VAT_rate input box
    "Recoverable diesel VAT rate (%)", min_value=0.0, max_value=40.0,                       #title and % can max be 40 
    value=float(budget_defaults["vat_rate"]), step=0.5, disabled=not exclude_vat,           #steps of 0,5 for the VAT
    key=budget_key + "_vat",                                                                #VAT input box has it's own key
)
st.sidebar.caption("If excluding recoverable VAT, enter and check your own rate. "         #comment for user
                   "Enter revenue and other costs on the same VAT basis.")

price_options = ["Latest benchmark", "Enter my own price"]                     #how the diesel price will be calculated
if forecast is not None and forecast["price"] > 0:                             #forecast price must be positive
    price_options.append("ML estimate")                                        #we also have a ML estimate 
source_index = 1 if selected_plan != "New plan" and same_currency else 0        #default value is "latest benchmark"
price_source = st.sidebar.selectbox(                                            #dropdown for "Planning price source"
    "Planning price source", price_options, index=source_index,
    key=budget_key + "_price_source",                                            #gives the dropdown its own key
)
if price_source == "Enter my own price":                                      #if user selects his price
    price = st.sidebar.number_input(                                          #box where user puts his price
        f"Your planning diesel price ({currency}/L)", min_value=0.0,          #title of that box
        value=float(budget_defaults["price"]), step=0.01, format="%.3f",      #characteristics of the box
        key=budget_key + "_price",                                            # we give the box its own key
    )
    st.sidebar.caption("Enter this price directly on your chosen VAT basis; "   #info to user
                       "the app does not deduct VAT a second time.")
else:
    pump_price = latest_pump_price                                      #latest pump price 
    if price_source == "ML estimate":                                   #did the user pick ML estimate?
        pump_price = forecast["price"]                                  #forecast price is the price calculated by our ML model
    price = budget_price(pump_price, exclude_vat, vat_rate)             #apply selected VAT to the estimated price or benchmark 
st.sidebar.write(f"Planning price used: {currency} {price:.3f}/L")      #displays the planning price we selected
shock = st.sidebar.slider(                                              #we create a slider for custome price change (we store it in "shock")
    "Custom diesel-price change (%)", min_value=-100.0, max_value=150.0,     #min and max values 
    value=float(defaults["shock"]), step=5.0, key=key + "_shock",            # we move in 5% steps 
)

# 8. Calculate the budget and show the three key figures.
result = calculate_budget(litres, price, revenue, other_costs)                       #result contains diesel cost, operating result, margin and break-even price
scenarios = scenario_table(litres, price, revenue, other_costs, shock, currency)     #build table with current plan, +10 percent etc..
cost_box, result_box, margin_box = st.columns(3)                                     #creates 3 boxes with motnhly diesel cost, monthly operating result and operating margin
cost_box.metric("Monthly diesel cost", f"{currency} {result['fuel_cost']:,.0f}")     #result montly diesel cost
result_box.metric("Monthly operating result", f"{currency} {result['profit']:,.0f}") #result operating result
if result["margin"] is None:
    margin_box.metric("Operating margin", "N/A (zero revenue)")
else:
    margin_box.metric("Operating margin", f"{result['margin']:.1f}%")               #result margin

# 9. Show the details in four tabs. (The charts use matplotlib)
budget_tab, history_tab, model_tab, saved_tab = st.tabs(                      #we create 4 tabs (like 4 windows)
    ["Budget & scenarios", "Price history", "ML estimate", "Saved plans"]     #name of the tabs
)

with budget_tab:                                                     #we work inside the budget tab: One row and one bar per scenario, then the break-even price.
    st.subheader("What happens if diesel prices change?")                              #title
    st.write("Litres, revenue and other costs stay constant in these scenarios.")      #subtitle
    st.dataframe(scenarios.round(3), hide_index=True)                                  #values rounded to three decimal
    fig, ax = plt.subplots(figsize=CHART_SIZE, layout="constrained")                   #chart size
    ax.bar(["Current", "+10%", "+30%", "Custom"], scenarios[f"Operating result ({currency})"])       #chart infos
    ax.axhline(0, color=plt.rcParams["text.color"], linewidth=0.8)                                   #chart cosmetics
    ax.set_ylabel(f"Monthly operating result ({currency})")                                  #y axis of Chart: "monthly operating result"
    st.pyplot(fig, width=CHART_WIDTH)
    plt.close(fig)                                                                           #to avoid accumulating open figures across reruns

    if result["break_even"] is None:                                                                 #Break-Even   
        st.info("With zero diesel use, diesel-price changes do not affect this budget.")             #in case user has no diesel use
    elif result["break_even"] < 0:                                                                   #negative break-even price = revenue doesnt cover costs
        st.warning("Revenue does not cover other costs, even if diesel were free.")
    else:
        st.write(f"Break-even diesel price: {currency} {result['break_even']:.3f}/L")                  #BE-price based on user inputs
    st.caption("Scenarios are assumptions, not predictions of a conflict or its consequences.")        #comments
  
    report = scenarios.copy()                                                     #copy will be downloaded as a CSV file, with the entire table
    report["Country"] = country_name                                              #everything for the download
    report["Monthly litres"] = litres
    report[f"Monthly revenue ({currency})"] = revenue
    report[f"Other monthly costs ({currency})"] = other_costs
    report["Exclude recoverable VAT"] = exclude_vat
    report["VAT rate (%)"] = vat_rate
    if is_swiss:
        report["Reference month"] = latest_date.strftime("%Y-%m")
    else:
        report["Reference date"] = latest_date.strftime("%Y-%m-%d")
    st.download_button("Download scenarios (CSV)", report.to_csv(index=False),
                       file_name="diesel_scenarios.csv", mime="text/csv")

with history_tab:                                                                                          #we move to the Price history tab

    st.subheader(f"Historical {period}ly pump prices")                                                     #subheader
    st.caption("National consumer benchmarks including taxes. Your fleet's actual price may differ.")      #comment
    lookbacks = [12, 36, 60] if is_swiss else [52, 156, 260]                                               #lookbacks in weeks (EU) or months (CH)
    observations = st.selectbox(f"{period.capitalize()}s to display", lookbacks + [len(history)], index=1) #infos on the table...
    displayed = history.tail(observations)
    fig, ax = plt.subplots(figsize=CHART_SIZE, layout="constrained")
    ax.plot(displayed["date"], displayed[price_column])
    ax.set_ylabel(f"Diesel pump price ({currency}/L)")
    ax.tick_params(axis="x", labelrotation=25)
    st.pyplot(fig, width=CHART_WIDTH)
    plt.close(fig)
    st.write(f"Displayed range: {currency} {displayed[price_column].min():.3f} "
             f"to {currency} {displayed[price_column].max():.3f}/L")
    st.download_button("Download country history (CSV)", history.to_csv(index=False),
                       file_name=f"diesel_history_{country}.csv", mime="text/csv")

with model_tab:                                              #Machine Learning estimate tab
    
    st.subheader(f"A one-{period} price estimate")           #subheader
    if forecast is None:
        st.info(f"At least 30 consecutive-{period} price pairs are needed for this model.")       #min requirement for our ML model
    else:
        estimate_date = forecast["date"].strftime(date_format)                                   
        st.write(f"Estimate for {estimate_date}: {currency} {forecast['price']:.3f}/L")                   #estimated date and diesel price
        st.write(f"Test mean absolute error is {currency} {forecast['model_error']:.4f}/L "               #average size of its price errors per litre
                 f"for the model and {currency} {forecast['baseline_error']:.4f}/L for the baseline.")    #baseline usesthe previous observed price as the next estimate
        if forecast["method"] == BASELINE:
            st.info("No regression beat the unchanged-price baseline when the method was "                 #ML wasnt better than the baseline   
                    "chosen, so the estimate equals the latest observed price.")
        elif forecast["model_error"] < forecast["baseline_error"]:
            st.success("The model was more accurate than the baseline in this test.")                     #ML error smaller than baseline error
        else:
            st.info("The unchanged-price baseline was at least as accurate in this test.")
        comparison = forecast["comparison"]                                                     #"ML + Baseline + observed price" chart
        fig, ax = plt.subplots(figsize=CHART_SIZE, layout="constrained")
        for column in ["Observed price", "Model estimate", "Unchanged-price baseline"]:         #infos on the chart
            ax.plot(comparison["date"], comparison[column], label=column)
        ax.set_ylabel(f"Pump price ({currency}/L)")
        ax.legend()
        ax.tick_params(axis="x", labelrotation=25)
        st.pyplot(fig, width=CHART_WIDTH)
        plt.close(fig)
        test_start = forecast["test_start"].strftime(date_format)
        test_end = forecast["test_end"].strftime(date_format)
        st.caption(f"The test covers {forecast['test_rows']} {period}s ({test_start} to {test_end}). "     #infos to the user on lenght of test      
                   f"The tested model was fitted on {forecast['train_rows']} earlier observations.")        #infos on lenght of training data
        st.write(f"Method used: {forecast['method']}.")                                                     #zb regression or baseline
        if not forecast["shared_history"]:
            st.write("This price history is too short for the longer comparison. A linear "
                     f"regression on the previous {period}'s price is fitted on the oldest 60% of "
                     "the price pairs (at most 156), compared with the unchanged-price baseline "
                     "on the next 20% and tested on the newest 20%.")
        else:
            if is_swiss:
                st.write("Two Ridge regressions learn from past monthly changes in the Swiss "
                         "price. One uses only the latest change. The other uses the last three "
                         "changes and their recent average.")
            else:
                st.write("Two Ridge regressions learn from past weekly price changes in all EU "
                         "countries in the dataset. One uses the selected country's own recent "
                         "changes. The other uses the typical (median) change across the EU "
                         "countries in the preceding weeks.")
            st.write("Both are fitted on data before 2021. The method with the lowest error for "
                     f"{country_name} from 2021 to 2023 is kept; the unchanged-price baseline "
                     "can win too. For the test, that method is refitted on data before 2024 "
                     f"and then stays fixed while it estimates each later {period}.")
        st.write("After testing, the method is refitted on all available observations "
                 "for the next estimate. Past accuracy does not guarantee future accuracy.")
        st.caption("Model prices include taxes. If selected for the budget, the estimate is "
                   "used as a single planning price for the whole month.")

with saved_tab:                                                                      #Save the current inputs with SQLite and list the saved plans 
   
    st.subheader("Save the current inputs")                                               #header
    plan_name = st.text_input("Plan name", value="Monthly fleet budget", max_chars=100)   #text box with name
    inputs = {"country": country, "litres": litres, "price": price,                       #dictionary with inputs we want to save 
              "revenue": revenue, "other_costs": other_costs,
              "exclude_vat": exclude_vat, "vat_rate": vat_rate, "shock": shock}
    if st.button("Save plan"):                                                             #Create the Save plan button
        try:
            save_plan(plan_name, inputs)                                                       #name + dictionnary to SQLite database
            st.success("Saved. Select it under Starting inputs on your next interaction.")
        except ValueError as error:                                                             #error zb empty plan name
            st.error(str(error))
    saved_plans = load_plans()
    saved_plans.insert(3, "currency", saved_plans["country"].map(country_currency))           #currency column in 3rd position
    st.dataframe(saved_plans, hide_index=True)
    
    if not saved_plans.empty:                                                # Let the user select and delete saved plan by its database ID
        # Map each plan ID to the label shown in the dropdown.
        plan_labels = {}
        for i in range(len(saved_plans)):
            row = saved_plans.iloc[i]
            plan_labels[int(row["id"])] = f"#{row['id']} - {row['name']}"

        # index=None leaves the dropdown empty until the user picks a plan.
        plan_id = st.selectbox(
            "Plan to delete", list(plan_labels), index=None,
            format_func=plan_labels.get, key="saved_plan_to_delete",
        )
        if st.button("Delete selected plan", disabled=plan_id is None):
            delete_plan(plan_id)
            # Reload the table and the sidebar without the deleted plan. #test
            st.rerun()
    st.caption("Everyone using the same deployed app can see its saved plans. "
               "Local cloud files can disappear after a restart or redeployment.")

# 10. Name the data source.
st.caption(f"Source: {source}. Prices are in {currency} per litre.")        #sources are European Commission and Swiss Federal Institute of Stats
st.markdown(f"[Source and reporting methodology]({source_page})")

# END AI-GENERATED CODE [AI-04] test
