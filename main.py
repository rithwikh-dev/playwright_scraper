import os
import time 
from urllib.parse import urljoin, urlparse
from playwright.sync_api import sync_playwright
import requests

START_URL = "https://gustineusd.org"
SAVE_FOLDER = "downloaded_pdfs"
HISTORY_FILE = "history.txt"  # Permanent log of downloaded URLs

# Set to a small number (like 20) to test, or 9999 to grab all subfolders
MAX_PAGES = 9999

os.makedirs(SAVE_FOLDER, exist_ok=True)

# Load previously downloaded URLs into RAM at startup for instant O(1) lookup
if os.path.exists(HISTORY_FILE):
  with open(HISTORY_FILE, "r", encoding="utf-8") as f:
    downloaded_pdfs = set(line.strip() for line in f)
else:
  downloaded_pdfs = set()  # pdfs we've already downloaded

print(f"Loaded {len(downloaded_pdfs)} previously downloaded PDFs from history.")

# setup crawling with trackers
pages_to_visit = [START_URL]  # pages to check for links
visited_pages = set()  # pages we've already visited
new_downloads_count = 0  # tracks only new PDFs downloaded during this run

with sync_playwright() as p:

  # UPGRADE 4: Changed to headless=True so the browser runs silently in the background
  browser = p.chromium.launch(headless=True)

  # Open history.txt in append mode ('a') so new URLs are saved immediately
  with open(HISTORY_FILE, "a", encoding="utf-8") as history_log:

    # loop while there are folders left in the pages_to_visit list (and under MAX_PAGES limit)
    while pages_to_visit and len(visited_pages) < MAX_PAGES:
      current_url = pages_to_visit.pop(0)

      # skip if we've already visited this page

      if current_url in visited_pages:
        continue
      visited_pages.add(current_url)

      # Show how many pages we've visited vs. how many are left in line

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
            # UPGRADE 1: Create matching local subfolders based on the current page's URL path
            page_path = urlparse(current_url).path
            rel_folder = page_path.replace("/documents", "", 1).strip("/")
            target_folder = (
                os.path.join(SAVE_FOLDER, *rel_folder.split("/"))
                if rel_folder
                else SAVE_FOLDER
            )
            os.makedirs(target_folder, exist_ok=True)

            filename = os.path.basename(clean_path)
            filepath = os.path.join(target_folder, filename)

            # Safety net: If two files in the SAME subfolder still have the exact same name, add _1, _2, etc.
            base_name, extension = os.path.splitext(filename)
            counter = 1
            while os.path.exists(filepath):
              filename = f"{base_name}_{counter}{extension}"
              filepath = os.path.join(target_folder, filename)
              counter += 1

            # Show running total of newly downloaded PDFs

            print(
                f"  -> Downloading ({new_downloads_count + 1}): {filepath}"
            )

            # Stream directly to disk with requests

            with requests.get(full_url, stream=True) as r:
              if r.ok:
                with open(filepath, "wb") as f:
                  for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)

                # UPGRADE 3: Only mark as downloaded AFTER the file successfully saves
                downloaded_pdfs.add(full_url)
                new_downloads_count += 1

                # Save URL to history.txt immediately so progress is never lost

                history_log.write(full_url + "\n")
                history_log.flush()

                # UPGRADE 4: Polite half-second pause so we don't overwhelm the server
                time.sleep(0.5)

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
    f" {new_downloads_count} new PDFs ({len(downloaded_pdfs)} total in"
    " history)."
)
