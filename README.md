# Indian IPO analysis

This project combines annual Indian IPO data and explores the relationship between subscription levels and listing-day gains. The included raw files cover 2006–2024. The original data source and collection method are not documented in this repository.

## Run the analysis

Use Python 3.11, create a virtual environment, and install the dependencies:

```bash
python -m venv .venv
# Activate the environment using the command for your operating system.
python -m pip install -r requirements.txt
python "ipo_analysis_pipeline code.txt"
python "Correlation Check.py"
```

The pipeline reads `data/00_raw/ipo_report_listing_day_gainYYYY.csv`. It writes the combined CSV and Parquet files to `OUTPUT/`, and a timestamped report, yearly statistics and charts to `ANALYSIS/`. Existing master files in `OUTPUT/` are overwritten. The correlation check reads the generated master CSV.

## Measures and limitations

Listing gain is the percentage change from issue price to the listing-day close, as supplied in the raw data. Subscription values represent multiples of shares offered in each category. Success rate is the share of records with a known listing gain above zero. Correlation calculations use available pairs. Correlation describes association and does not establish causation. Listing gains do not account for allocation probability, fees or the price at which an investor could trade.

The pipeline reports numeric values it could not parse, missing gains and subscriptions, and exact duplicate rows removed, and remaining potential duplicate company/listing-date rows. It retains the latter for review. Missing required columns and unreadable inputs stop the run. Check the source data and duplicate records before drawing conclusions.
