from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
 
BASE_URL = "https://ai.baapcompany.com/"
SECTIONS = ["products", "utilities", "services", "team", "contact"]
 
def scrape_page(url, page):
    page.goto(url, timeout=20000)
    html = page.content()
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)
    return text if text else "No content found."
 
def build_pdf(filename, content_dict):
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(filename)
    story = []
    for section, content in content_dict.items():
        story.append(Paragraph(f"<b>{section.capitalize()}</b>", styles["Heading2"]))
        story.append(Paragraph(content, styles["Normal"]))
        story.append(Spacer(1, 12))
    doc.build(story)
 
if __name__ == "__main__":
    kb = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
 
        for sec in SECTIONS:
            url = BASE_URL + sec
            print(f"Scraping: {url}")
            kb[sec] = scrape_page(url, page)
 
        browser.close()
 
    build_pdf("baapAI_sections.pdf", kb)
    print("PDF created: baapAI_sections.pdf")