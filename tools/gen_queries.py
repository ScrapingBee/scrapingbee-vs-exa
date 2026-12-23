#!/usr/bin/env python3
"""Build the input lists that don't need crawling: search queries, Indeed
search URLs, and AI prompts.

    python tools/gen_queries.py

Writes 1000 lines into each of:
  targets/google/queries.txt      plain queries (the dedicated API takes a term)
  targets/bing|brave|yahoo|duckduckgo/urls.txt   the same queries as search URLs
  targets/indeed/urls.txt         job-title x city search URLs
  targets/chatgpt/prompts.txt     prompts (gemini reads this file too)
"""

from itertools import product
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parent.parent
TARGETS = ROOT / "targets"
N = 1000

# --- search queries ---------------------------------------------------------
# Built from real commercial-intent shapes: a thing, sometimes a qualifier,
# plus a modifier people actually type. Mixed head and long tail.

THINGS = [
    "car rental", "flight tickets", "hotel booking", "travel insurance", "cruise deals",
    "noise cancelling headphones", "mechanical keyboard", "gaming laptop", "4k monitor",
    "robot vacuum", "air fryer", "espresso machine", "standing desk", "office chair",
    "electric scooter", "mountain bike", "running shoes", "hiking boots", "winter jacket",
    "smart watch", "fitness tracker", "wireless earbuds", "bluetooth speaker", "soundbar",
    "dash cam", "home security camera", "video doorbell", "smart thermostat", "air purifier",
    "pet insurance", "dog food", "cat litter box", "aquarium filter",
    "credit card", "savings account", "mortgage rates", "personal loan", "car insurance",
    "web hosting", "vpn service", "password manager", "project management software",
    "crm software", "accounting software", "email marketing tool", "cloud storage",
    "electric car", "used suv", "tire deals", "car battery", "motor oil",
    "mattress", "memory foam pillow", "blackout curtains", "area rug", "dining table",
    "lawn mower", "pressure washer", "cordless drill", "tool set", "garden hose",
    "baby stroller", "car seat", "high chair", "diaper subscription",
    "protein powder", "multivitamin", "yoga mat", "dumbbell set", "treadmill",
    "coffee subscription", "meal kit delivery", "wine club", "grocery delivery",
    "online course", "language app", "coding bootcamp", "resume builder",
    "tax software", "llc formation", "business bank account", "invoice software",
    "solar panels", "heat pump", "window replacement", "roof repair",
    "moving company", "storage unit", "cleaning service", "pest control",
]

QUALIFIERS = [
    "", "", "", "for beginners", "for small business", "for students", "for travel",
    "under 100", "under 500", "2026", "with free shipping", "near me",
]

MODIFIERS = [
    "discount code", "best", "review", "price", "deals", "coupon",
    "vs competitors", "cheap", "how to choose", "alternatives",
]


def search_queries(n=N):
    seen, out = set(), []
    for mod, qual, thing in product(MODIFIERS, QUALIFIERS, THINGS):
        q = " ".join(x for x in (thing, qual, mod) if x)
        if q not in seen:
            seen.add(q)
            out.append(q)
            if len(out) == n:
                return out
    raise SystemExit(f"only produced {len(out)} queries, need {n}")


# --- Indeed -----------------------------------------------------------------

JOB_TITLES = [
    "dental hygienist", "registered nurse", "software engineer", "data analyst",
    "warehouse associate", "truck driver", "customer service representative",
    "medical assistant", "physical therapist", "pharmacy technician",
    "electrician", "plumber", "hvac technician", "welder", "carpenter",
    "accountant", "financial analyst", "bookkeeper", "tax preparer",
    "project manager", "product manager", "business analyst", "scrum master",
    "marketing manager", "social media manager", "content writer", "graphic designer",
    "sales representative", "account executive", "real estate agent",
    "teacher", "substitute teacher", "school counselor", "librarian",
    "chef", "line cook", "bartender", "server", "barista",
    "security guard", "janitor", "landscaper", "forklift operator",
    "human resources manager", "recruiter", "payroll specialist",
    "paralegal", "legal assistant", "police officer", "firefighter",
]

CITIES = [
    "Houston, TX", "New York, NY", "Los Angeles, CA", "Chicago, IL", "Phoenix, AZ",
    "Philadelphia, PA", "San Antonio, TX", "San Diego, CA", "Dallas, TX", "Austin, TX",
    "Jacksonville, FL", "Columbus, OH", "Charlotte, NC", "Indianapolis, IN",
    "Seattle, WA", "Denver, CO", "Boston, MA", "Nashville, TN", "Portland, OR",
    "Las Vegas, NV",
]


def indeed_urls(n=N):
    out = []
    for city, title in product(CITIES, JOB_TITLES):
        out.append(
            f"https://www.indeed.com/jobs?q={quote_plus(title)}&l={quote_plus(city)}&start=0"
        )
        if len(out) == n:
            return out
    raise SystemExit(f"only produced {len(out)} Indeed URLs, need {n}")


# --- AI prompts -------------------------------------------------------------

PROMPT_TEMPLATES = [
    "How to apply for {thing} in the United States",
    "What is the best {thing} for a family of four",
    "Compare the top three {thing} providers in 2026",
    "Explain how {thing} works to someone with no background",
    "What should I look for when choosing {thing}",
    "What are the hidden costs of {thing}",
    "Is {thing} worth it for a small business",
    "What are the main alternatives to {thing}",
    "Write a short checklist for evaluating {thing}",
    "What mistakes do people make when buying {thing}",
]

PROMPT_THINGS = [
    "a payment card service", "travel insurance", "a business bank account",
    "a mortgage", "a personal loan", "health insurance", "car insurance",
    "pet insurance", "a credit card with cashback", "a retirement account",
    "a web hosting plan", "a VPN service", "cloud storage", "a CRM system",
    "accounting software", "an email marketing tool", "a project management tool",
    "a password manager", "an electric car", "a used car warranty",
    "solar panels for a home", "a heat pump", "home security monitoring",
    "a moving company", "a storage unit", "a cleaning service",
    "a meal kit subscription", "a grocery delivery service", "a coffee subscription",
    "an online course platform", "a coding bootcamp", "a language learning app",
    "a gym membership", "a fitness tracker", "a mattress", "a standing desk",
    "a gaming laptop", "noise cancelling headphones", "a robot vacuum",
    "a smart thermostat", "an air purifier", "a dash cam", "an electric scooter",
    "a mountain bike", "running shoes", "a baby stroller", "a car seat",
    "a tax preparation service", "an LLC formation service", "a real estate agent",
    "a financial advisor", "a pet sitter", "a wedding venue", "a photographer",
    "a domain registrar", "an SEO agency", "a payroll provider", "a recruiting agency",
    "a phone plan", "home internet service", "a streaming bundle",
    "a student loan refinance", "a high yield savings account", "a brokerage account",
    "a crypto exchange", "a budgeting app", "an identity theft protection service",
    "a home warranty", "renters insurance", "life insurance", "disability insurance",
    "a roof repair contractor", "a window replacement company", "a landscaping service",
    "a pest control service", "an HVAC contractor", "an electrician", "a plumber",
    "a car rental for a long trip", "a cruise", "an all inclusive resort",
    "a travel credit card", "airport lounge access", "a passport renewal service",
    "a visa application service", "an international SIM card", "travel vaccinations",
    "a bike insurance policy", "a motorcycle loan", "an RV rental",
    "a boat insurance policy", "a storage container", "a shipping service",
    "a print on demand service", "an e-commerce platform", "a dropshipping supplier",
    "a payment gateway", "an invoicing tool", "a time tracking app",
    "a customer support helpdesk", "a live chat tool", "a survey tool",
]


def prompts(n=N):
    seen, out = set(), []
    for tpl, thing in product(PROMPT_TEMPLATES, PROMPT_THINGS):
        p = tpl.format(thing=thing)
        if p not in seen:
            seen.add(p)
            out.append(p)
            if len(out) == n:
                return out
    raise SystemExit(f"only produced {len(out)} prompts, need {n}")


# --- write ------------------------------------------------------------------

def write(target: str, filename: str, lines: list[str], header: str) -> None:
    path = TARGETS / target / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {header}\n# {len(lines)} lines, generated by tools/gen_queries.py\n\n"
                    + "\n".join(lines) + "\n")
    print(f"  {len(lines):>5}  {path.relative_to(ROOT)}")


def main() -> None:
    queries = search_queries()
    print("writing input lists:")

    write("google", "queries.txt", queries, "Search queries for the ScrapingBee Google API")

    for target, template in [
        ("bing", "https://www.bing.com/search?q={q}&cc=US"),
        ("brave", "https://search.brave.com/search?q={q}&source=web"),
        ("yahoo", "https://search.yahoo.com/search?p={q}"),
        ("duckduckgo", "https://html.duckduckgo.com/html/?kl=us-en&q={q}&s=0"),
    ]:
        urls = [template.format(q=quote_plus(q)) for q in queries]
        write(target, "urls.txt", urls, f"{target} search URLs — same queries on every engine")

    write("indeed", "urls.txt", indeed_urls(), "Indeed job search URLs (job title x city)")
    write("chatgpt", "prompts.txt", prompts(), "Prompts for the ChatGPT API (gemini reads this file too)")


if __name__ == "__main__":
    main()
