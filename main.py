from playwright.sync_api import sync_playwright

TARGET_URL = "https://www.gustineusd.org/documents" 

with sync_playwright() as p:

    # launches physical browser if headless=False, browser physically opens
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()

    print("opening page...")
    page.goto(TARGET_URL, wait_until="domcontentloaded")

    # Wait until at least one link appears on the screen
    page.wait_for_selector("a", timeout=10000)
    page.wait_for_timeout(2000)

    # Get all the links on the page
    links = page.eval_on_selector_all(
    "a[href]", "elements => elements.map(e => e.getAttribute('href'))"
    )

    print(f"Found {len(links)} total links. Here are the first 10:")
    for link in links[:10]:
      print(" ->", link)

    page.wait_for_timeout(5000)
    browser.close()