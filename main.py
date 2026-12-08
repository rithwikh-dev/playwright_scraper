import os
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright
import requests

START_URL = "https://www.gustineusd.org/documents"
SAVE_FOLDER = "downloaded_pdfs"

# UPGRADE 1: Set to a small number (like 20) to test, or 9999 to grab all subfolders
MAX_PAGES = 9999

os.makedirs(SAVE_FOLDER, exist_ok=True)

# setup crawling with trackers
pages_to_visit = [START_URL]  # pages to check for links
visited_pages = set()  # pages we've already visited
downloaded_pdfs = set()  # pdfs we've already downloaded

with sync_playwright() as p:

  # launches physical browser if headless=False, browser physically opens
  browser = p.chromium.launch(headless=False)

  # loop while there are folders left in the pages_to_visit list (and under MAX_PAGES limit)
  while pages_to_visit and len(visited_pages) < MAX_PAGES:
    current_url = pages_to_visit.pop(0)

    # skip if we've already visited this page
    if current_url in visited_pages:
      continue
    visited_pages.add(current_url)

    #  Show how many pages we've visited vs. how many are left in line
    print(
        f"\n[{len(visited_pages)} visited | {len(pages_to_visit)} in queue]"
        f" Scanning folder: {current_url}"
    )

    page = browser.new_page()
    try:
      page.goto(current_url, wait_until="domcontentloaded")

      # Wait until at least one link appears on the screen
      page.wait_for_selector("a", timeout=10000)
      page.wait_for_timeout(2000)

      # Get all the links on the page
      links = page.eval_on_selector_all(
          "a[href]", "elements => elements.map(e => e.getAttribute('href'))"
      )
    except Exception as e:
      print(f"Error loading page {current_url} due to error: {e}")
      page.close()
      continue
    page.close()

    for link in links:
      if not link:
        continue

      full_url = urljoin(current_url, link)
      clean_path = urlparse(full_url).path

      # CASE A: Download PDF using Python 'requests' (uses almost zero memory)
      if clean_path.lower().endswith(".pdf"):
        if full_url not in downloaded_pdfs:
          downloaded_pdfs.add(full_url)
          filename = os.path.basename(clean_path)
          filepath = os.path.join(SAVE_FOLDER, filename)

          # UPGRADE 1: Show running total of downloaded PDFs
          print(f"  -> Downloading ({len(downloaded_pdfs)}): {filename}")
          # FIX 2: Stream directly to disk with requests
          with requests.get(full_url, stream=True) as r:
            if r.ok:
              with open(filepath, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                  f.write(chunk)

      # CASE B: Add subfolder to To-Do list
      elif (
          "/documents/" in clean_path
          and "gustineusd.org" in urlparse(full_url).netloc
      ):
        if full_url not in visited_pages and full_url not in pages_to_visit:
          pages_to_visit.append(full_url)

  browser.close()

print(
    f"\nFinished! Visited {len(visited_pages)} folders and downloaded"
    f" {len(downloaded_pdfs)} PDFs."
)
