# Stock and Industry ETF Analysis and Forecasting

**Software Requirements Specification**  
Version 1.0, 15 December 2026  
Python Data Analysis, course 1005404843, section 002

## 1. Purpose and release scope

For a given industry and period, did the selected stocks outperform the industry exchange-traded fund (ETF), and how much risk accompanied those returns? Can a model forecast volatility over the next five trading sessions more accurately than a simple historical estimate?

The system will let a student analyst answer both questions with public market data. A reviewer must be able to reproduce each comparison from the saved data, inspect the underlying records and check the forecast against later observations.

### What a successful session looks like

An analyst selects banking and a date range. The dashboard shows three stocks and one ETF over the same dates. The analyst identifies the largest drawdown, opens the relevant daily record, checks the forecast error and exports the evidence. Each output identifies the same analysis run.

### Release priorities

| Priority | Work included | Completion rule |
| --- | --- | --- |
| P0, core | Automatic collection, storage, analysis, dashboard, record details and both exports | Pass tests T01–T09 and retain evidence for all six analysis stages. |
| P1, extensions | Watchlists, risk alerts, portfolio backtesting and model management | Verify each feature independently before claiming optional credit. |
| Outside scope | Order execution, live trading, personal account access and investment advice | Use public end-of-day data only. |

### How to read this specification

The course brief sets the grading and submission rules summarized in Section 8. The team proposes the sample, calculation conventions, models and acceptance thresholds in Sections 2–7. This document describes planned behavior. It makes no claim about realized returns or model performance.

## 2. Sample selection and data collection

### Proposed coverage

Start with three to five years of daily observations for 15 mainland Chinese stocks, five industry ETFs and the CSI 300 market reference. The following research groups are provisional. Confirm the tickers, listing histories and index coverage before freezing the sample.

| Industry | Candidate stocks | ETF exposure to verify |
| --- | --- | --- |
| New energy | BYD, CATL, LONGi Green Energy | New energy |
| Distilled spirits | Kweichow Moutai, Wuliangye, Luzhou Laojiao | Chinese liquor |
| Banking | ICBC, China Merchants Bank, China Construction Bank | Banking |
| Semiconductors | SMIC, NAURA, AMEC | Semiconductors |
| Healthcare | Hengrui Pharma, WuXi AppTec, Mindray | Healthcare |

**D01. Match the instruments.** Record each ETF’s tracked index, coverage, verification date and source. Flag differences in industry scope. Do not imply that all three stocks were ETF constituents throughout the period. Document substitutions and retain the previous sample version.

**D02. Define the comparison.** Compare each stock separately with its industry ETF. Show the median of the three stock metrics as a summary. Use the CSI 300 as market context only. State that a fixed selection of surviving companies limits generalization to the whole industry.

### Collection requirements

**F01. Collect automatically.** On initialization, retrieve the selected history through AKShare. While the service is running, check for completed sessions daily at 18:00 Shanghai time. On restart, catch up missed sessions. Support manual refresh and scheduled replay of a dated local snapshot.

**F02. Recover from interruptions.** Log the provider, endpoint, instrument, request range, collection time, row counts and error. Retry failed requests twice, retain successful symbols and flag stale data. Replaying the same batch must leave clean row counts and metrics unchanged.

## 3. User workflows and outputs

### From overview to evidence

| ID and view | User action | Required response |
| --- | --- | --- |
| F03  Collection | Open the job history or retry a failure. | Show last success, next run, source, missing symbols, rejected rows and retry outcome. |
| F04  Dashboard | Choose dates, industry, asset type or symbol. | Update cards, comparison chart and table together. Show the effective dates, coverage and run ID. |
| F05  Daily records | Sort or page through records and open one row. | Show symbol, date, raw close, adjusted close, volume, daily return, quality flags and source batch. |
| F06  Risk analysis | Select a stock and its peer ETF. | Plot growth from 100, drawdown and rolling volatility. Display signed differences and mark gaps. |
| F07  Forecasts | Choose an instrument, forecast date and model. | Show the five-session target window, forecast, baseline, realized value when known and evaluation period. |

**F08. Explain missing results.** Reject reversed date ranges. If no rows match, retain filters and offer a reset. If history is too short, explain which calculation lacks data. Show a pending state for an unobserved target. Never substitute zero for a missing value.

### Export requirements

**F09. Excel workbook.** Export all matching rows across pages to an XLSX file with separate sheets for daily records, summary measures and run metadata. Preserve leading zeros in tickers, numeric precision, date types, units and active filters.

**F10. Word analysis report.** Generate a DOCX with the research question, effective window, sample coverage, key measures, labeled charts, baseline comparison and evidence-based conclusions. State which instrument had a smaller drawdown and by how much, or explain why the comparison is unavailable.

Both exports must use one completed run. If a refresh finishes during export, keep the original snapshot. The generated analysis report and the course submission described in Section 8 serve different audiences.

## 4. Analysis rules and visual evidence

### A01–A03. Prepare comparable observations

**A01. Clean the data.** Count missing fields, duplicate keys, conflicting values, nonpositive prices and unusual moves by instrument. Remove exact duplicates from the clean series, quarantine conflicts and retain verified extreme moves. Show counts before and after cleaning.

**A02. Join and reshape.** Join quotes to instrument metadata by exchange and ticker. Attach the industry mapping valid for the run. Check join cardinality, then pivot daily returns into a date-by-instrument matrix. Report unmatched keys and any unexpected row multiplication.

**A03. Aggregate.** Group by industry, instrument, asset type and year. Report valid observations, cumulative return, annualized volatility and maximum drawdown. Show the stock median beside the ETF only when all three stocks qualify over the same window.

### A04. Time series and measurements

Use one adjusted closing-price convention for stocks and ETFs in each run. Keep the raw close for inspection. An ETF market quote and a fund’s net asset value are distinct fields. Record the adjustment choice and snapshot date using the [AKShare ETF data reference](https://akshare.akfamily.xyz/data/fund/fund_public.html).

| Measure | Calculation and display convention |
| --- | --- |
| Daily return | Divide today’s adjusted close by the previous session’s close and subtract 1. Require both observations. |
| Period return | Divide the last common close by the first and subtract 1. Rebase each series to 100 at the common start. |
| Annualized volatility | Multiply the sample standard deviation of daily returns by √252. Show percentages and the observation count. |
| Maximum drawdown | At each close, compute 1 minus price divided by the highest price so far. Report the largest loss as a positive percentage. |
| Trend and spread | Use week-end and month-end closes and rolling 7- and 30-session volatility. Report stock minus ETF in percentage points. |

Align peers on common sessions. Do not fill suspended or missing prices. Flag incomplete paths and suppress drawdown for a broken path. Exclude incomplete rolling windows. The dashboard must disclose excluded dates and the effective comparison sample.

## 5. Forecasting and interpretation

### A05. Predict five-session volatility

**Target.** After session t closes, predict volatility for t+1 through t+5. Define the target as the sample standard deviation of those five daily returns multiplied by √252. Store the forecast origin and the five target dates. Calculate the realized value only after all five returns are available.

**Features.** Use information available at the forecast origin, including lagged returns, trailing 5-, 10- and 20-session volatility, price momentum and relative trading volume. Reject any sample with an incomplete feature or target window during evaluation. Preserve the latest eligible features for live forecasts.

| Method | Role in the comparison |
| --- | --- |
| Historical baseline | Use the annualized volatility of the preceding five returns ending at t. This defines the reference error. |
| Ridge regression | Fit a linear model with standardized numeric features. Fit the scaler on training data only. |
| Random forest regression | Test whether nonlinear feature relationships reduce error. Save the random seed and model settings. |

### Evaluation rules

Split distinct trading dates in chronological order, using approximately 70% for training, 15% for validation and 15% for final testing. Keep all symbols on the same date together. Remove training or validation rows whose targets reach the next partition. Apply the gap to dates before expanding them into instrument rows. See [scikit-learn time series splitting](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html).

Select the model on validation mean absolute error (MAE). Freeze its settings before testing. Report MAE and root mean squared error (RMSE) in volatility percentage points on identical rows for all three methods. Show counts, dates, per-instrument errors and the unweighted mean across instruments. Report underperformance honestly.

### A06. Visualize the findings

Use Plotly for interactive charts and Matplotlib for report figures. Include a return comparison, drawdown chart, risk–return scatterplot and predicted versus realized volatility plot. Give each figure a title, units, period, legend and a short conclusion supported by the displayed numbers.

## 6. Storage, reproducibility and extensions

### F11. Keep inputs and results separate

Use FastAPI, SQLite and a browser interface built with HTML, CSS and JavaScript. Use pandas and NumPy for analysis and scikit-learn for modeling. Keep market data separate from the existing personal ledger. No personal transaction files are required.

| Logical tables | Required contents and integrity rules |
| --- | --- |
| instruments, industry_map | Exchange, ticker, type, name, industry, matched ETF, tracked index, mapping source and sample version. |
| collection_jobs, raw_quotes | Job ID, source, request time, status, source row, trade date and unmodified price and volume fields. Preserve retrieval history. |
| clean_quotes | Snapshot, instrument, date, raw and adjusted closes, adjustment convention, volume and flags. Enforce one row per snapshot, instrument and date. |
| analysis_runs, metrics | Run ID, snapshot, sample version, filters, calculation settings, period, instrument, metric, unit, value and count. |
| model_runs, forecasts | Model version, training cutoff, parameters, seed, evaluation scores, instrument, origin, horizon, prediction and realized value when available. |

**N01. Reproduce a run.** Save dependency versions and input identifiers. A rerun with the same snapshot, settings and random seed must reproduce displayed results to the stated precision. If adjusted history changes, refresh the affected series as a new snapshot.

**N02. Remain usable offline.** During an outage, allow browsing and export of the latest successful run. Display its date and a stale-data notice. Log errors without exposing personal file paths.

### Optional features and acceptance conditions

| ID | Feature | Evidence of completion |
| --- | --- | --- |
| E01 | Watchlist | Add and remove symbols. Verify the list survives a restart. |
| E02 | Risk alerts | Set a volatility threshold. Record one alert per crossing with the date, observed value and threshold. |
| E03 | Backtest | Compare a monthly rebalanced equal-weight stock basket with its ETF over common dates. Disclose costs and timing. |
| E04 | Model management | Register, enable, disable and switch versions. Retain each version’s metrics and original forecast history. |

## 7. Acceptance tests

Run these tests against a fixed snapshot and small, controlled fixtures. Record the build, input version, actual result, pass or fail status and screenshot or log for each test. The numeric examples below use synthetic inputs.

| Test | Action | Pass condition |
| --- | --- | --- |
| T01  F01–F03 | Start an unattended collection. Repeat it, then simulate failure for one symbol. | A scheduled job runs without upload. No clean duplicates appear. Successful rows remain and a retry is logged. |
| T02  F11, N01 | Open a saved analysis, trace a metric to its source and rerun it. | Raw quotes and results occupy separate tables. Source, collection time and displayed values are reproducible. |
| T03  A01–A03 | Add an exact duplicate, a conflicting close and an unknown ticker to a fixture. | Counts reconcile. The conflict is isolated, the unmatched key is listed and the join adds no duplicate observations. |
| T04  A04 | Use consecutive closes of 100, 120 and 90. Then remove the middle quote. | Complete data give a −10% period return and 25% maximum drawdown. The broken path has no reported drawdown. |
| T05  A05 | Check the last target date in each split and score all methods on the same test rows. | No target crosses a split boundary. The report shows MAE, RMSE, baseline and evaluation counts. |
| T06  F04–F08, A06 | Filter an industry, open one day, then choose an empty range. | Charts, cards and records agree. Detail opens with source fields. Empty filters produce an explanation. |
| T07  F09 | Export 125 matched records with 20 rows per screen. | The workbook contains 125 daily rows and the filtered summary. Tickers retain leading zeros. |
| T08  F10 | Export a report while newer data arrive. Open the document. | Run ID, metrics and charts match the original view. Figures are readable and conclusions identify the period. |
| T09  N02 | Disconnect the source after one good run. Request the newest unrealized target. | The previous run remains usable, the stale state is visible and the future outcome is marked pending. |

For E01–E04, retain a separate before-and-after demonstration for every extension claimed. Resolve failed core tests before preparing final screenshots.

## 8. Team delivery and course assessment

### Proposed responsibilities for three or four students

| Workstream | Deliverables and handoff |
| --- | --- |
| Data and storage | Validate the sample, schedule collection and preserve snapshots. Supply the schema, clean dataset and quality counts. |
| Analysis and forecasting | Implement the comparisons, features and evaluation. Supply reproducible figures and a conclusion for each stage. |
| Interface and exports | Build the filters, details and exports. Check that one run produces consistent screen, workbook and report values. |
| Integration and reporting | Coordinate acceptance tests, optional features, screenshots, course report and presentation. In a three-person team, share these tasks. |

Elect a team lead. Record actual contributions and workload percentages totaling 100% in the final report. Each member must be able to explain their decisions and interpret their results.

### Recommended delivery order

1. Verify the five industry matches and test one complete stock–ETF pair before collecting the full sample. Freeze a dated fallback snapshot.
2. Complete the six analysis stages and retain data, results and conclusions for each. Finish this work before the last class.
3. Run the acceptance tests, collect real screenshots and verify both exports. Add optional features only after the core workflow passes.

### Assessment and submission

The course assigns 50 points to analysis, 20 to the five mandatory system functions, 10 to optional features, 10 to the report and 10 to the defense. The mandatory functions are collection, storage, data export, interactive visualization and analysis report export.

**Last class.** Prepare a six-minute slide presentation covering the problem, data source and scale, core operations, architecture, findings, model evaluation and division of work. A live demonstration is not required.

**Submission.** Upload the course report as a PDF to Xuexitong by 15 January 2027 at 23:59 Shanghai time, subject to course updates. Use the provided cover, an abstract of up to 300 Chinese characters, three to five keywords, eight chapters, real screenshots, a contribution appendix and a setup appendix with initialization steps.

Follow Table 3 for the chapter order. Cover introduction, data and system, cleaning, reshaping and aggregation, time series, modeling, visualization and export, then conclusions and limitations.

**Course reference.** Python Data Analysis, first semester 2026–2027, assignment brief dated 14 December 2026, Sections I–VI and Tables 1–3.
