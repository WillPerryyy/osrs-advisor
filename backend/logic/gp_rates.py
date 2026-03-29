"""Scrape hourly profit from rendered OSRS wiki money-making guide pages.

Uses WikiClient.get_page_html() to fetch the fully-rendered HTML for each
money-making guide page and extracts the 'Profit per hour' value from the
Mmgtable infobox that the wiki renders.
"""
import logging

from bs4 import BeautifulSoup

from backend.scraper.wiki_client import WikiClient

logger = logging.getLogger(__name__)


def fetch_hourly_profit(page_title: str, client: WikiClient) -> int | None:
    """Return GP/hr for a money-making method, or None if unparseable.

    Strategy 1: Find a <th> cell containing "profit" and extract the
    coins-pos / coins-neg span value from its sibling <td>.

    Strategy 2: Fall back to data-mmg-cost-pk × data-mmg-qty attributes
    that the wiki injects for JavaScript consumers.
    """
    html = client.get_page_html(page_title)
    if not html:
        return None

    soup = BeautifulSoup(html, "lxml")

    # Strategy 1 — find header cell containing "profit"
    for th in soup.find_all("th"):
        if "profit" not in th.get_text(strip=True).lower():
            continue
        # The value cell is the next <td> sibling in the same row
        td = th.find_next_sibling("td")
        if not td:
            # Some tables use separate rows (th row, td row)
            row = th.parent
            if row:
                next_row = row.find_next_sibling("tr")
                td = next_row.find("td") if next_row else None
        if not td:
            continue
        span = td.find("span", class_=lambda c: c and ("coins-pos" in c or "coins-neg" in c))
        if span:
            raw = span.get_text(strip=True).replace(",", "").replace("\xa0", "")
            try:
                val = int(raw)
            except ValueError:
                continue
            if "coins-neg" in (span.get("class") or []):
                return -val
            return val

    # Strategy 2 — data-mmg-* attributes
    el = soup.find(attrs={"data-mmg-cost-pk": True, "data-mmg-qty": True})
    if el:
        try:
            pk  = float(el["data-mmg-cost-pk"])
            qty = float(el["data-mmg-qty"])
            if pk and qty:
                return int(pk * qty)
        except (ValueError, TypeError, KeyError):
            pass

    logger.debug("No profit found for %r", page_title)
    return None


def fetch_training_gp(wiki_url: str, client: WikiClient) -> int | None:
    """Return GP/hr cost or profit for a training method, or None.

    Training pages don't use Mmgtable — looks for 'cost', 'profit', or 'gp'
    header cells and extracts the adjacent coins span. A negative return value
    means the method costs GP per hour; positive means it earns GP.
    """
    # Extract page title from URL: https://...wiki/w/Blast_Furnace → Blast_Furnace
    if not wiki_url:
        return None
    page_title = wiki_url.split('/w/', 1)[-1].split('#')[0]
    if not page_title:
        return None

    html = client.get_page_html(page_title)
    if not html:
        return None

    soup = BeautifulSoup(html, "lxml")

    # Search table headers for cost/profit/gp related columns
    keywords = ('cost per hour', 'profit per hour', 'gp/hr', 'cost/hr',
                 'hourly cost', 'hourly profit', 'profit', 'cost')

    for th in soup.find_all('th'):
        text = th.get_text(strip=True).lower()
        if any(kw in text for kw in keywords):
            td = th.find_next_sibling('td')
            if not td:
                row = th.parent
                if row:
                    next_row = row.find_next_sibling('tr')
                    td = next_row.find('td') if next_row else None
            if not td:
                continue
            span = td.find('span', class_=lambda c: c and ('coins-pos' in c or 'coins-neg' in c))
            if span:
                raw = span.get_text(strip=True).replace(',', '').replace('\xa0', '')
                try:
                    val = int(raw)
                except ValueError:
                    continue
                # Negate cost (player pays GP) so negative = cost
                if 'coins-neg' in (span.get('class') or []) or 'cost' in text:
                    return -val
                return val

    return None
