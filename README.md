# Diesel Budget Planner

The Diesel Budget Planner helps trucking companies estimate their monthly diesel costs and operating profit and compare different diesel price scenarios. It uses historical data and a simple machine learning model to estimate the next weekly diesel price for supported EU countries and the next monthly diesel price for Switzerland.

[Open the Streamlit app](https://cs-funproject-1-bzrxjumiagup3wdtvlg5ah.streamlit.app/)

## Data sources

- `data/diesel_history.csv` contains weekly EU diesel prices including taxes. The published prices were converted from EUR per 1,000 litres to EUR per litre. [European Commission, Weekly Oil Bulletin](https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en)
- `data/diesel_history_ch.csv` contains monthly Swiss diesel prices including taxes, in CHF per litre. [Swiss Federal Statistical Office, table su-d-05.02.91](https://statistik.admin.ch/de/asset/36970598)
- `data/source_metadata.json` records the EU dataset's source, retrieval time, units, and conversion.

## Use of generative AI

We used OpenAI's ChatGPT to develop and refine the project idea and to plan the structure of the application. We used ChatGPT and Anthropic's Claude to produce and revise the versions of the Python source files submitted with the project.

The `price_model.py`, `refresh_data.py`, and `checks.py` modules were generated in full using ChatGPT. Comments in the source files identify the AI-generated code and cite the tool used.

For `app.py` and `diesel_engine.py`, the team wrote individual Python functions and short code snippets. We used ChatGPT to integrate those contributions into the application, streamline the code, and generate additional sections. We used Claude to revise the resulting versions. Examples of functions the team originally wrote are `country_currency()`, which selects the currency for the chosen country, and `budget_price()`, which adjusts the benchmark price when recoverable VAT is excluded. The source-code comments document the AI contributions to both files.

If the Streamlit link doesn't open, please write us an email: tim.greger@student.unisg.ch