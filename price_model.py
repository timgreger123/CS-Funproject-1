# BEGIN AI-GENERATED CODE [AI-02]
# Source: OpenAI. (2026). ChatGPT [Large language model]. https://chatgpt.com/
# Initial version delivered on 20 November 2026.
# Swiss monthly estimates added on 24 November 2026.
# Shared European training and standalone data loading added on 30 November 2026.
# Scope: The entire module, including feature preparation, model selection,
# chronological testing, and the next-period diesel price estimate.
# Revised on 1 December 2026 with: Anthropic. (2026). Claude [Large language model]. https://claude.ai/
# Scope of the revision: three unused entries removed from the result dictionary.

"""Estimate the next weekly EU or monthly Swiss diesel price."""

from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


WEEK = timedelta(days=7)
MONTH = pd.DateOffset(months=1)

# Resolve the CSV path relative to this Python file so it also works when
# the program is started from a different working directory.
EU_HISTORY_FILE = Path(__file__).resolve().parent / "data" / "diesel_history.csv"

# Fit candidate models on data before 2021, choose a method on data from
# 2021 through 2023, and measure test accuracy on observations from 2024 onward.
VALIDATION_START = pd.Timestamp("2021-01-01")
TEST_START = pd.Timestamp("2024-01-01")
BASELINE = "Last observed price"


def make_price_pairs(history, interval=WEEK, price_column="price_eur_per_litre"):
    """Pair each observed price with the price exactly one period earlier."""
    history = history.sort_values("date")
    pairs = pd.DataFrame({
        "date": history["date"],
        "previous_price": history[price_column].shift(),
        "actual_price": history[price_column],
    })

    # shift() moves values by one row. Check the dates as well, because
    # neighbouring rows can be more than one week or month apart.
    adjacent = history["date"].shift() + interval == history["date"]
    return pairs.loc[adjacent].reset_index(drop=True)


def regression_rows(prices, interval):
    """Build predictors for each country and reporting date."""
    # Each row of prices is a date and each column is a country.
    # Differences between log prices describe proportional changes, which
    # makes price movements easier to compare across different price levels.
    changes = np.log(prices).diff()

    values = {
        "actual_price": prices,
        "previous_price": prices.shift(),
        "target_change": changes,
        "lag1": changes.shift(),
        "lag2": changes.shift(2),
        "lag3": changes.shift(3),
        "trend": changes.rolling(4).mean().shift(),
    }

    if interval == WEEK:
        # Take the median across countries for each week. A large price
        # movement in a single country has less influence on the median.
        market_change = changes.median(axis=1)

        for lag in (1, 2, 3):
            # Shift the market signal back by at least one week. For a
            # forecast of week 40, market1 contains the change in week 39.
            # The prices of EU countries in week 40 are therefore excluded
            # from the predictors for week 40.
            values[f"market{lag}"] = pd.DataFrame({
                country: market_change.shift(lag)
                for country in prices.columns
            })

    # Reshape the tables so that a row represents one country on one date.
    # The regressions can then learn from observations across EU countries.
    return pd.DataFrame({
        name: frame.rename_axis(columns="country").stack(future_stack=True)
        for name, frame in values.items()
    })


def candidate_predictions(training, rows, candidates):
    """Fit the candidate regressions and return their price estimates."""
    # The baseline assumes that the next price equals the previous price.
    # Keeping it first means it wins ties when we choose a method.
    predictions = pd.DataFrame({BASELINE: rows["previous_price"]})

    for method, columns in candidates.items():
        # StandardScaler puts the predictors on comparable scales using
        # the training data. Ridge penalises large regression coefficients.
        model = make_pipeline(StandardScaler(), Ridge())
        model.fit(training[columns], training["target_change"])
        predicted_change = model.predict(rows[columns])

        # The model predicts a change in the log price. Convert it into
        # a multiplier and apply it to the previous price per litre.
        predictions[method] = rows["previous_price"] * np.exp(predicted_change)

    return predictions


def forecast_result(next_price, next_date, method, testing, predictions,
                    train_rows, validation_rows, refit_rows, shared_history):
    """Package the next forecast and the historical test comparison."""
    observed = testing["actual_price"].to_numpy()
    selected = predictions[method].to_numpy()
    baseline = predictions[BASELINE].to_numpy()

    # Store the three series side by side so they can be plotted together.
    comparison = pd.DataFrame({
        "date": testing["date"].to_numpy(),
        "Observed price": observed,
        "Model estimate": selected,
        "Unchanged-price baseline": baseline,
    })

    # Mean absolute error averages the size of each miss in EUR/L or CHF/L.
    # Taking the absolute value prevents positive and negative errors
    # from cancelling each other out.
    return {
        "price": float(next_price),
        "date": next_date,
        "method": method,
        "model_error": float(np.abs(observed - selected).mean()),
        "baseline_error": float(np.abs(observed - baseline).mean()),
        "comparison": comparison,
        "train_rows": train_rows,
        "validation_rows": validation_rows,
        "test_rows": len(testing),
        "test_start": comparison["date"].iloc[0],
        "test_end": comparison["date"].iloc[-1],
        "refit_rows": refit_rows,
        "shared_history": shared_history,
    }


def estimate_shared_price(history, interval, price_column, market_history):
    """Select a method on 2021–2023 data and test it on data from 2024."""
    if history.empty or "country" not in history:
        return None

    country = history["country"].iloc[0]
    latest_date = history["date"].max()
    next_date = latest_date + interval

    if interval == WEEK and market_history is not None:
        # The selected country is already in history. Add only the other
        # EU countries from the CSV to avoid duplicate country-date rows.
        peers = market_history.loc[market_history["country"] != country]
        source = pd.concat([peers, history], ignore_index=True)
        frequency = "W-MON"

        # Both regressions train on observations from several countries.
        # The first uses the country-specific inputs for each observation.
        # The second uses price changes across the shared EU market.
        candidates = {
            "Shared regression: local price movements": [
                "lag1", "lag2", "lag3", "trend",
            ],
            "Shared regression: European market movements": [
                "market1", "market2", "market3",
            ],
        }
    elif interval == MONTH:
        # Swiss prices are monthly and in CHF. Train this regression
        # on the Swiss price history using monthly changes.
        source = history
        frequency = "MS"
        candidates = {
            "Monthly regression: latest price movement": ["lag1"],
            "Monthly regression: four recent price movements": [
                "lag1", "lag2", "lag3", "trend",
            ],
        }
    else:
        return None

    if not pd.tseries.frequencies.to_offset(frequency).is_on_offset(latest_date):
        return None

    # If another country has newer reports, keep only dates up to
    # the selected country's last observation.
    source = source.loc[source["date"] <= latest_date]

    # Insert missing weeks or months as empty rows so that shift() always
    # means one reporting period. The next period has no actual price yet.
    prices = source.pivot(
        index="date", columns="country", values=price_column
    ).asfreq(frequency)
    prices.loc[next_date] = np.nan
    rows = regression_rows(prices, interval)

    # Use the same complete dates for every candidate and the baseline.
    # Otherwise, one method could look better simply because it was
    # evaluated on easier dates.
    feature_columns = list(dict.fromkeys(
        column for columns in candidates.values() for column in columns
    ))
    examples = rows.dropna(subset=["target_change", *feature_columns])
    dates = examples.index.get_level_values("date")
    selected_country = examples.index.get_level_values("country") == country

    # The date cutoffs apply to all countries in training. Validation and
    # testing measure accuracy for the selected country alone.
    training = examples.loc[dates < VALIDATION_START]
    validation = examples.loc[
        (dates >= VALIDATION_START) & (dates < TEST_START) & selected_country
    ]
    testing = examples.loc[(dates >= TEST_START) & selected_country]
    next_input = rows.loc[[(next_date, country)]]

    if min(len(training), len(validation), len(testing)) < 12:
        return None
    if next_input[["previous_price", *feature_columns]].isna().any().any():
        return None

    # Select the method with the lowest validation error before examining
    # its test performance. The last-price baseline is a candidate too.
    validation_predictions = candidate_predictions(training, validation, candidates)
    validation_errors = validation_predictions.sub(
        validation["actual_price"], axis=0
    ).abs().mean()
    method = validation_errors.idxmin()

    # Refit using observations up to the end of 2023. The regression
    # coefficients stay fixed while scoring the later test observations.
    before_test = examples.loc[dates < TEST_START]
    test_predictions = candidate_predictions(before_test, testing, candidates)

    # After the historical test, use all available observations to fit
    # the chosen method for the upcoming week or month.
    next_predictions = candidate_predictions(examples, next_input, candidates)
    next_price = next_predictions[method].iloc[0]

    return forecast_result(
        next_price, next_date, method, testing.reset_index(), test_predictions,
        len(before_test), len(validation), len(examples), shared_history=True,
    )


def estimate_local_price(history, interval, price_column):
    """Use a local regression when the longer comparison cannot run."""
    examples = make_price_pairs(history, interval, price_column).tail(156)
    if len(examples) < 30:
        raise ValueError("The model needs at least 30 adjacent-period price pairs.")

    # For shorter histories, fit on the oldest 60%, select on the next
    # 20%, and keep the newest examples for a separate test.
    train_end = int(len(examples) * 0.60)
    validation_end = int(len(examples) * 0.80)
    training = examples.iloc[:train_end]
    validation = examples.iloc[train_end:validation_end]
    before_test = examples.iloc[:validation_end]
    testing = examples.iloc[validation_end:]

    method_name = "Local regression: previous price"
    features = ["previous_price"]
    model = LinearRegression().fit(training[features], training["actual_price"])
    validation_estimate = model.predict(validation[features])

    # Choose the regression only if it improves on carrying the last
    # observed price forward during validation.
    regression_error = (validation["actual_price"] - validation_estimate).abs().mean()
    baseline_error = (validation["actual_price"] - validation["previous_price"]).abs().mean()
    method = method_name if regression_error < baseline_error else BASELINE

    model.fit(before_test[features], before_test["actual_price"])
    predictions = pd.DataFrame({
        BASELINE: testing["previous_price"],
        method_name: model.predict(testing[features]),
    })

    # Start with the baseline. When validation selected the regression,
    # refit it on all available examples and use the latest price as input.
    latest = history.sort_values("date").iloc[-1]
    next_price = latest[price_column]
    if method == method_name:
        model.fit(examples[features], examples["actual_price"])
        next_input = pd.DataFrame({"previous_price": [latest[price_column]]})
        next_price = model.predict(next_input)[0]

    return forecast_result(
        next_price, latest["date"] + interval, method, testing, predictions,
        len(before_test), len(validation), len(examples), shared_history=False,
    )


def estimate_next_price(history, interval=WEEK, price_column="price_eur_per_litre",
                        market_history=None):
    """Estimate the next price using the available EU or Swiss history."""
    # The weekly forecast can load the full EU history from the project's
    # local CSV when the caller only supplied the selected country's history.
    if interval == WEEK and market_history is None and "country" in history:
        try:
            market_history = pd.read_csv(
                EU_HISTORY_FILE,
                usecols=["date", "country", price_column],
                parse_dates=["date"],
            )
        except (OSError, ValueError):
            market_history = None

    forecast = estimate_shared_price(history, interval, price_column, market_history)
    if forecast is not None:
        return forecast

    return estimate_local_price(history, interval, price_column)


def estimate_next_week(history):
    """Estimate the next weekly EUR price for existing callers."""
    return estimate_next_price(history)


# END AI-GENERATED CODE [AI-02]
