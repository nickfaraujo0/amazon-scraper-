# -*- coding: utf-8 -*-
"""
Amazon Laptop Scraper
Scrapes laptop product data from Amazon India and saves to a local CSV file.

Usage:
    python3 webscraping.py

Requirements:
    pip3 install -r requirements.txt
"""

import os
import time
import random
import pandas as pd
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    NoSuchElementException, TimeoutException, InvalidSessionIdException,
    WebDriverException,
)
from bs4 import BeautifulSoup


def clean_price(price: str) -> str:
    """Strip trailing punctuation Amazon sometimes appends (e.g. '36,990.')."""
    return price.rstrip('.,') if price != "N/A" else price

# ---------------------------------------------------------------------------
# Configuration  (edit these to customise the scrape)
# ---------------------------------------------------------------------------

# Base search URL — &page=N is appended automatically for each page
SEARCH_URL = "https://www.amazon.in/s?k=laptop&s=popularity-rank"

# How many search-result pages to scrape (~15–20 laptops per page)
MAX_PAGES = 5

# CSV saved next to this script
OUTPUT_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "Amazon_laptops.csv"
)

# Products whose name matches NONE of these keywords are skipped
LAPTOP_KEYWORDS = [
    "laptop", "notebook", "macbook", "chromebook",
    "thinkpad", "ideapad", "vivobook", "zenbook",
    "tuf", "omen", "victus", "inspiron", "pavilion",
    "loq", "envy", "spectre", "rog", "gaming laptop",
    "hp 15", "hp 14", "dell 15", "dell 14",
]

# Print raw HTML of each search page for inspection (for debugging)
DEBUG_SAVE_HTML = False


# ---------------------------------------------------------------------------
# Browser
# ---------------------------------------------------------------------------

def create_driver() -> uc.Chrome:
    options = uc.ChromeOptions()
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--lang=en-IN")
    driver = uc.Chrome(options=options, headless=False, version_main=148)
    return driver


# ---------------------------------------------------------------------------
# Link extraction
# ---------------------------------------------------------------------------

PRODUCT_LINK_SELECTORS = [
    "div[data-component-type='s-search-result'] h2 a.a-link-normal",
    "h2.a-size-mini a.a-link-normal",
    "a.a-link-normal[href*='/dp/']",
]


def extract_asin(url: str) -> str:
    try:
        return url.split("/dp/")[1].split("/")[0].split("?")[0]
    except IndexError:
        return url


def extract_product_links(soup: BeautifulSoup) -> list[str]:
    for selector in PRODUCT_LINK_SELECTORS:
        tags = soup.select(selector)
        hrefs = [t.get("href", "") for t in tags if "/dp/" in t.get("href", "")]
        if hrefs:
            seen: set[str] = set()
            clean: list[str] = []
            for h in hrefs:
                base = h.split("?")[0]
                full = base if base.startswith("http") else "https://www.amazon.in" + base
                asin = extract_asin(full)
                if asin not in seen:
                    seen.add(asin)
                    clean.append(full)
            print(f"  🔗 {len(clean)} unique links  (selector: {selector[:55]})")
            return clean
    return []


# ---------------------------------------------------------------------------
# Field extraction — waits for element to be present & non-empty
# ---------------------------------------------------------------------------

def wait_for_text(driver, css: str, timeout: int = 6) -> str:
    """Wait up to `timeout` seconds for a CSS element with non-empty text."""
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, css))
        )
        text = driver.find_element(By.CSS_SELECTOR, css).text.strip()
        return text if text else "N/A"
    except (NoSuchElementException, TimeoutException):
        return "N/A"


def get_text(driver, *selectors: str) -> str:
    for sel in selectors:
        try:
            t = driver.find_element(By.CSS_SELECTOR, sel).text.strip()
            if t:
                return t
        except Exception:
            continue
    return "N/A"


def get_ratings(driver) -> str:
    """Extract star rating — tries multiple selectors and formats."""
    # Try the aria-label on the star widget first (most reliable)
    for sel in [
        "i[class*='a-icon-star'] span.a-icon-alt",
        "span[class*='a-icon-alt']",
        "#acrPopover span.a-icon-alt",
        "#averageCustomerReviews span.a-icon-alt",
    ]:
        try:
            elements = driver.find_elements(By.CSS_SELECTOR, sel)
            for el in elements:
                t = el.get_attribute("textContent").strip()
                if t and "out of" in t:
                    return t
        except Exception:
            continue
    return "N/A"


def is_laptop(name: str) -> bool:
    n = name.lower()
    return any(kw in n for kw in LAPTOP_KEYWORDS)


# ---------------------------------------------------------------------------
# Incremental save
# ---------------------------------------------------------------------------

def save_csv(data: dict, path: str) -> None:
    pd.DataFrame(data).to_csv(path, index=False, encoding="utf-8-sig")


# ---------------------------------------------------------------------------
# Main scraper
# ---------------------------------------------------------------------------

def scrape_amazon_laptops() -> None:
    driver = create_driver()

    data: dict[str, list] = {
        "Name": [], "Current_price": [], "Original_price": [],
        "Ratings": [], "Availability": [],
    }
    count = 0
    visited_asins: set[str] = set()

    # ── Initial load ────────────────────────────────────────────────────────
    delay = random.uniform(4, 7)
    print(f"⏳ Opening Amazon in {delay:.2f}s ...")
    time.sleep(delay)
    driver.get(SEARCH_URL)
    time.sleep(random.uniform(3, 5))

    if "404" in driver.current_url or "Page Not Found" in driver.title:
        print("❌ Could not load Amazon search page.")
        driver.quit()
        return

    print(f"✅ Connected: {driver.title[:80]}\n")

    # ── Page loop — explicit URL-based pagination ────────────────────────────
    for page_num in range(1, MAX_PAGES + 1):
        page_url = f"{SEARCH_URL}&page={page_num}"
        print(f"━━━ Page {page_num}/{MAX_PAGES} ━━━")

        try:
            driver.get(page_url)
            # Wait until at least one search result card appears
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "div[data-component-type='s-search-result']")
                )
            )
        except (InvalidSessionIdException, WebDriverException) as e:
            if "invalid session" in str(e).lower() or "session deleted" in str(e).lower():
                print("\n⚠️  Chrome was closed. Saving data collected so far...")
            else:
                print(f"\n⚠️  Browser error on page {page_num}: {e.__class__.__name__}")
            break
        except TimeoutException:
            print("  ⚠️  Search results didn't load — Amazon may be blocking. Stopping.")
            break

        time.sleep(random.uniform(2, 4))

        if DEBUG_SAVE_HTML:
            dbg = os.path.join(os.path.dirname(OUTPUT_FILE), f"debug_p{page_num}.html")
            with open(dbg, "w", encoding="utf-8") as f:
                f.write(driver.page_source)
            print(f"  💾 HTML → {dbg}")

        soup = BeautifulSoup(driver.page_source, "lxml")
        links = extract_product_links(soup)

        if not links:
            print("  ⚠️  No product links — possible CAPTCHA. Check the browser window.")
            break

        new_links = [l for l in links if extract_asin(l) not in visited_asins]
        skipped_dups = len(links) - len(new_links)
        print(f"  📋 {len(new_links)} new  |  {skipped_dups} already scraped\n")

        if not new_links:
            print("  ℹ️  All products on this page already seen. Moving on.\n")
            continue

        # ── Product loop ─────────────────────────────────────────────────────
        for link in new_links:
            asin = extract_asin(link)
            visited_asins.add(asin)

            # Navigate to product page
            try:
                driver.get(link)
            except (InvalidSessionIdException, WebDriverException) as e:
                if "invalid session" in str(e).lower() or "session deleted" in str(e).lower():
                    print("\n⚠️  Chrome was closed mid-scrape. Saving collected data...")
                    save_csv(data, OUTPUT_FILE)
                    driver.quit() if hasattr(driver, 'session_id') else None
                    return
                print(f"  ⚠️  Nav error ({e.__class__.__name__}): {link[:70]}")
                continue

            # Wait for title — signals the page has loaded
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "span#productTitle"))
                )
            except TimeoutException:
                pass  # page may have loaded differently, still try to extract

            # Scroll a bit to trigger lazy-loaded price elements
            driver.execute_script("window.scrollTo(0, 500)")
            time.sleep(random.uniform(1.0, 2.5))

            # ── Extract fields ────────────────────────────────────────────────
            name = get_text(driver, "span#productTitle",
                            "span.a-size-large.product-title-word-break")

            # Try several price selectors to handle different page layouts
            current_price = clean_price(get_text(
                driver,
                "span.a-price.priceToPay span.a-price-whole",
                "span#priceblock_ourprice",
                "span#priceblock_dealprice",
                "span.a-price-whole",
            ))

            try:
                original_price = driver.find_element(
                    By.CSS_SELECTOR,
                    "span.a-price.a-text-price span.a-offscreen",
                ).text.strip() or "N/A"
            except Exception:
                original_price = "N/A"

            ratings = get_ratings(driver)
            availability = get_text(driver, "#availability span", "#availability")

            # ── Filters ────────────────────────────────────────────────────────
            if name == "N/A":
                continue
            if not is_laptop(name):
                print(f"  ⏭️   Not a laptop: {name[:65]}")
                continue
            if current_price == "N/A":
                print(f"  ⚠️  No price found, skipping: {name[:55]}")
                continue

            if original_price == "N/A":
                original_price = current_price

            data["Name"].append(name)
            data["Current_price"].append(current_price)
            data["Original_price"].append(original_price)
            data["Ratings"].append(ratings)
            data["Availability"].append(availability)
            count += 1
            print(f"  ✔ [{count}] ₹{current_price:>10}  {name[:60]}")

        # ── Incremental save after each page ─────────────────────────────────
        if data["Name"]:
            save_csv(data, OUTPUT_FILE)
            print(f"\n  💾 CSV saved — {count} laptops so far\n")

    # ── Final summary ────────────────────────────────────────────────────────
    df = pd.DataFrame(data)
    df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")
    print(f"\n{'═'*60}")
    print(f"✅  Done!  {count} laptops saved to:")
    print(f"   {OUTPUT_FILE}")
    print(f"{'═'*60}\n")
    if not df.empty:
        print(df[["Name", "Current_price", "Ratings", "Availability"]]
              .to_string(index=False, max_rows=10))
    driver.quit()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    scrape_amazon_laptops()