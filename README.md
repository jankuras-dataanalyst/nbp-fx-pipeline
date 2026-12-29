# NBP exchange rates and gold prices

How strong is the Polish zloty? This project collects the exchange rates (since 2002) and the gold prices (since 2013)
published by the National Bank of Poland (NBP), prepares them with pandas and shows them in a Power BI report.
The data is updated automatically every working day.

**[Open the Power BI report](https://app.powerbi.com/view?r=eyJrIjoiMzEyZTFkMjktOGIwOS00NDFmLWE3OTEtODBiOGEyNzc0MzllIiwidCI6IjA1YzZhY2MwLWY5MzktNDg0OC1hMzA5LTgyZjkyOWQ0MzQyMSJ9)** ·
**[Project page with live rates](https://jankuras-dataanalyst.github.io/portfolio/projects/nbp-fx-pipeline.html)**

**Tools:** Python (pandas, matplotlib, seaborn), Power BI, GitHub Actions

## What the data shows

Data up to 28 December 2026. All charts and calculations are in [3_analysis.ipynb](3_analysis.ipynb).

- **The Swiss franc doubled** since 2002 (+100%). The euro is 25% more expensive, the pound is cheaper than in 2002.
- **The financial crisis of 2008–09 was the hardest time for the zloty:** in less than eight months the dollar became 84% and the franc 59% more expensive.
- **The biggest one-day jump** was the franc on 15 January 2015: +16.5%.
- **Gold rose by 115% in dollars, but by 190% in zloty** since 2013. The difference is the weaker zloty.

![How much each currency rose against PLN in a crisis](images/crises.png)

![Yearly change of each currency against PLN](images/yearly_change.png)

## How it works

| Step | File | What it does |
|---|---|---|
| 1 | [1_download_data.py](1_download_data.py) | downloads the new days from the NBP API and adds them to the files in `data/raw` |
| 2 | [2_prepare_data.py](2_prepare_data.py) | cleans and checks the data with pandas, calculates the changes, saves the tables in `data/clean` |
| 3 | [3_analysis.ipynb](3_analysis.ipynb) | answers six questions with simple tables and charts |
| 4 | [NBP FX Dashboard.pbix](NBP%20FX%20Dashboard.pbix) | the Power BI report, it reads the tables from `data/clean` on GitHub |

GitHub Actions runs steps 1 and 2 every working day at 12:30 UTC and saves the new files here
([update-data.yml](.github/workflows/update-data.yml)).

## Tables in data/clean

| File | One row is | Columns |
|---|---|---|
| `daily_rates.csv` | one currency on one day | date, code, mid (PLN for 1 unit), daily change |
| `yearly_change.csv` | one currency in one year | code, year, last rate of the year, change from the year before |
| `gold.csv` | one day | gold price in PLN and in USD, dollar rate |
| `currencies.csv` | one currency | code, name, is it still quoted, is it one of the four majors |
| `major_rates.csv` | one day | rates of EUR, USD, CHF and GBP side by side |

## What I had to watch out for

- **Repeated rows:** in January and February 2002 NBP listed the euro once for every country that already used it. The rows are identical, so I keep one.
- **Currencies disappear:** 21 of the 53 currencies are no longer quoted, mostly because the country adopted the euro. The column `is_active` marks the ones that are.
- **No rates on weekends and holidays:** the daily change is always a comparison with the previous working day.
- **A strange value is not always an error:** the franc really jumped by 16.5% in one day, when the Swiss central bank stopped keeping it cheap against the euro.

## Run it on your computer

```
pip install -r requirements.txt
python 1_download_data.py
python 2_prepare_data.py
```

Then open `3_analysis.ipynb` in VS Code or Jupyter.

## Author and licence

Jan Kuraś, Data Analyst. The code is available under the [MIT licence](LICENSE).

The rates and gold prices come from the National Bank of Poland ([NBP Web API](https://api.nbp.pl/en.html)); the changes and the prices in USD are my own calculations.
This is a portfolio project, not financial advice, and it is not connected with NBP.
