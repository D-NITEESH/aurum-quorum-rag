# Data Sources

## Annual Report PDFs (`data/documents/`)

Downloaded on `2026-12-18` (FAST PLAN scope: 3 tickers — `AAPL`, `MSFT`, `TSLA`):

| Ticker | File | Report | Source URL | Downloaded On |
|---|---|---|---|---|
| `AAPL` | `data/documents/AAPL_annual_report.pdf` | Apple Inc. FY2025 Annual Report | `https://www.annualreports.com/HostedData/AnnualReports/PDF/NASDAQ_AAPL_2025.pdf` | `2026-12-18` |
| `MSFT` | `data/documents/MSFT_annual_report.pdf` | Microsoft Corp. FY2025 Annual Report | `https://www.annualreports.com/HostedData/AnnualReports/PDF/NASDAQ_MSFT_2025.pdf` | `2026-12-18` |
| `TSLA` | `data/documents/TSLA_annual_report.pdf` | Tesla, Inc. FY2025 Annual Report | `https://www.annualreports.com/HostedData/AnnualReports/PDF/NASDAQ_TSLA_2025.pdf` | `2026-12-18` |

## Quarterly Financial Metrics (`data/seed/financials.csv`)

Downloaded on `2026-12-18` from Stock Analysis (`stockanalysis.com`) quarterly income statements (latest 4 reported quarters per ticker across all 5 tickers: `AAPL`, `MSFT`, `TSLA`, `AMZN`, `GOOGL`):

- `AAPL`: `https://stockanalysis.com/stocks/aapl/financials/?p=quarterly`
- `MSFT`: `https://stockanalysis.com/stocks/msft/financials/?p=quarterly`
- `TSLA`: `https://stockanalysis.com/stocks/tsla/financials/?p=quarterly`
- `AMZN`: `https://stockanalysis.com/stocks/amzn/financials/?p=quarterly`
- `GOOGL`: `https://stockanalysis.com/stocks/googl/financials/?p=quarterly`

### Fiscal-Label Caveat
Quarter labels in `data/seed/financials.csv` match `stockanalysis.com`'s **fiscal quarter** labels exactly as displayed on the site rather than calendar quarters:
- **Apple (`AAPL`)** has a fiscal year ending in September (e.g., `Q4 2026` corresponds to the quarter ended September 2026).
- **Microsoft (`MSFT`)** has a fiscal year ending in June (e.g., `Q1 2027` corresponds to the quarter ended September 2026).
- **Tesla (`TSLA`)**, **Amazon (`AMZN`)**, and **Alphabet (`GOOGL`)** use calendar-aligned fiscal quarters (`Q4 2025` through `Q3 2026`).
