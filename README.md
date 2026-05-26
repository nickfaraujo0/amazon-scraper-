# Amazon Laptop Scraper

A web scraping project that collects laptop product data from Amazon India and saves it to a local CSV file.

## Output

The scraper collects the following fields for each laptop:

| Field | Description |
|---|---|
| `Name` | Full product title |
| `Current_price` | Current selling price (₹) |
| `Original_price` | MRP / original price (₹) |
| `Ratings` | Star rating (e.g. `4.4 out of 5 stars`) |
| `Availability` | Stock status (e.g. `In stock`, `Only 2 left`) |

Results are saved to `Amazon_laptops.csv` in the project folder. The file is updated after each search page completes, so data is never lost if the script is interrupted.

## Requirements

- Python 3.10+
- Google Chrome browser (version 148+)

## Setup

```bash
# 1. Clone the repository
git clone https://github.com/MoorthyRJ/web_scraping_project.git
cd web_scraping_project

# 2. Install dependencies
pip3 install -r requirements.txt

# 3. (macOS only) Fix Python SSL certificates if you get SSL errors
open "/Applications/Python 3.12/Install Certificates.command"
```

## Usage

```bash
python3 webscraping.py
```

A Chrome browser window will open automatically and navigate Amazon's laptop search results. **Do not close the window** while it is running.

The scraper will print live progress:

```
⏳ Opening Amazon in 5.83 seconds...
✅ Connected: Amazon.in : laptop

━━━ Page 1/5 ━━━
  🔗 27 unique links
  📋 27 new | 0 already scraped

  ✔ [1]  ₹  52,690  HP 15, AMD Ryzen 5 7520U ...
  ✔ [2]  ₹  93,608  Lenovo LOQ Intel Core i7 ...
  💾 CSV saved — 19 laptops so far

✅  Done!  85 laptops saved to: Amazon_laptops.csv
```

## Configuration

Edit the constants at the top of `webscraping.py` to customise the scrape:

| Setting | Default | Description |
|---|---|---|
| `MAX_PAGES` | `5` | Number of search result pages to scrape (~17–25 laptops per page) |
| `SEARCH_URL` | Amazon laptop search | Change `k=laptop` to `k=gaming+laptop`, `k=macbook`, etc. |
| `LAPTOP_KEYWORDS` | List of brands/terms | Controls which products are kept vs. skipped |
| `DEBUG_SAVE_HTML` | `False` | Set to `True` to save raw HTML for debugging |

## Technologies Used

- **Python 3.x**
- **undetected-chromedriver** — bypasses Amazon's bot detection
- **Selenium WebDriver** — browser automation and pagination
- **BeautifulSoup4** — HTML parsing for product link extraction
- **Pandas** — data handling and CSV export

## How It Works

1. Opens a real Chrome browser window (not headless) using `undetected-chromedriver` to avoid bot detection
2. Loads Amazon's laptop search results page by page using explicit `?page=N` URL pagination
3. Extracts product links using multiple CSS selector fallbacks
4. Visits each product page individually to scrape name, price, rating, and availability
5. Scrolls the page to trigger lazy-loaded price elements before extracting
6. Filters out non-laptop accessories using keyword matching
7. Deduplicates products by ASIN across pages
8. Saves results to CSV incrementally after every page

## Disclaimer

⚠️ This project is for **educational purposes only**. Web scraping may violate a website's Terms of Service. Always:

- Check `robots.txt` before scraping
- Respect rate limits (this scraper uses random delays for this reason)
- Use official APIs for production or commercial use
- Obtain permission before scraping any website

For commercial Amazon data needs, use the official [Amazon Product Advertising API](https://affiliate-program.amazon.in/).
