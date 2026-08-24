import json
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

products_url = "https://itti.com.np/laptops-by-brands"
products_grid_class = "product-grid-layout"
product_link_selector = f".{products_grid_class} a[href^='/product/']"

options = webdriver.ChromeOptions()
options.add_argument("--headless=new")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--window-size=1920,1080")


def get_rendered_urls(driver):
    return driver.execute_script(
        "return Array.from(document.querySelectorAll(arguments[0]), "
        "link => link.href)",
        product_link_selector,
    )


def collect_page_urls(driver):
    WebDriverWait(driver, 20).until(
        lambda browser: browser.find_elements(By.CSS_SELECTOR, product_link_selector)
    )
    driver.execute_script("window.scrollTo(0, 0)")

    page_urls = {}
    previous_state = None
    stable_rounds = 0

    for _ in range(100):
        page_urls.update(dict.fromkeys(get_rendered_urls(driver)))

        page_state = (
            len(page_urls),
            driver.execute_script("return window.scrollY"),
            driver.execute_script("return document.body.scrollHeight"),
        )
        stable_rounds = stable_rounds + 1 if page_state == previous_state else 0
        if stable_rounds >= 3:
            break

        previous_state = page_state
        driver.execute_script("window.scrollBy(0, window.innerHeight * 0.8)")
        time.sleep(0.5)

    return page_urls

driver = webdriver.Chrome(options=options)
try:
    driver.get(products_url)
    product_urls = {}
    product_urls.update(collect_page_urls(driver))

    page_numbers = [
        int(link.get_attribute("aria-label").split()[1])
        for link in driver.find_elements(By.CSS_SELECTOR, "a[aria-label^='Page ']")
    ]
    total_pages = max(page_numbers)
    print(f"Page 1/{total_pages}: {len(product_urls)} URLs")

    for page_number in range(2, total_pages + 1):
        previous_page_urls = set(get_rendered_urls(driver))
        WebDriverWait(driver, 20).until(
            lambda browser: browser.find_elements(
                By.CSS_SELECTOR, "a[aria-label='Next page']"
            )
        )
        driver.execute_script(
            "document.querySelector(\"a[aria-label='Next page']\").click()"
        )
        WebDriverWait(driver, 20).until(
            lambda browser: browser.find_elements(
                By.CSS_SELECTOR,
                f"a[aria-label='Page {page_number} is your current page']",
            )
        )

        WebDriverWait(driver, 30).until(
            lambda browser: (
                bool(get_rendered_urls(browser))
                and set(get_rendered_urls(browser)).isdisjoint(previous_page_urls)
            )
        )

        page_urls = collect_page_urls(driver)
        product_urls.update(page_urls)
        print(f"Page {page_number}/{total_pages}: {len(product_urls)} URLs")

    products_grid = driver.find_element(
        By.CLASS_NAME, products_grid_class
    ).get_attribute("outerHTML")
finally:
    driver.quit()


with open("urls.json", "w") as file:
    json.dump(list(product_urls), file, indent=2)

print(f"Saved {len(product_urls)} URLs to urls.json")
