# **LinkedIn Hiring Alert System (Strict Geo Filter \+ Telegram Alerts)**

## **Objective**

Build an automated system that:

1. Monitors LinkedIn posts for hiring-related keywords  
2. Filters ONLY posts from:  
   * United States (US)  
   * United Kingdom (UK)  
   * Canada  
   * Europe (approved countries list below)  
3. Sends high-quality alerts to Telegram  
4. Rejects ALL other countries (Africa, Asia, Middle East, etc.)

---

## **1\. Configuration (Editable File)**

config.json

{ "active\_role": "media\_buyer",

"roles": { "media\_buyer": \[ "hiring meta ads", "looking for media buyer", "facebook ads expert needed", "paid social specialist", "performance marketer needed" \], "copywriter": \[ "hiring copywriter", "email marketer needed", "direct response copywriter" \] },

"allowed\_countries": \[ "United States", "USA", "United Kingdom", "UK", "Canada",

"Germany",  
"France",  
"Netherlands",  
"Spain",  
"Italy",  
"Sweden",  
"Norway",  
"Denmark",  
"Ireland",  
"Switzerland",  
"Belgium",  
"Austria",  
"Portugal",  
"Finland",  
"Poland",  
"Czech Republic",  
"Hungary",  
"Romania",  
"Greece"

\],

"allowed\_keywords": \[ "US-based", "UK-based", "Europe-based", "Remote US", "Remote UK", "Remote Europe", "North America", "EU only" \] }

---

## **2\. Search URL Generator**

For each keyword:

https://www.linkedin.com/search/results/content/?keywords={keyword}\&sortBy=date\_posted

Example: https://www.linkedin.com/search/results/content/?keywords=hiring%20meta%20ads\&sortBy=date\_posted

---

## **3\. Scraper (Playwright)**

Requirements:

* Use Playwright (Python or Node.js)  
* Use logged-in LinkedIn session (cookies)  
* Run every 30–60 minutes  
* Simulate human behavior (scrolling, delays)

Steps:

1. Open each search URL  
2. Scroll slowly (load recent posts)  
3. Extract:  
   * Post text  
   * Post URL  
   * Author name  
   * Timestamp  
   * Profile URL

---

## **4\. Deduplication**

* Store all processed post URLs in SQLite or JSON  
* Skip duplicates

---

## **5\. Location Detection (Critical Step)**

For each post, collect location signals from:

A. Profile location (PRIMARY SIGNAL)  
 B. Post text (AI detection)  
 C. Keyword hints (e.g. "US only", "Remote UK")

---

## **6\. AI Analysis**

Use OpenAI or Claude API.

Prompt:

"Analyze this LinkedIn post:

1. Is this a real hiring post for roles like media buyer, paid media, or Meta ads? (Yes/No)  
2. What country is the poster most likely based in?  
3. Does this post specify a target hiring location?

Return JSON: { "is\_hiring": true/false, "country": "string", "confidence": 0-1 }"

---

## **7\. STRICT GEO FILTER (CORE LOGIC)**

Normalize all detected locations.

Then apply:

IF ( profile\_location IN allowed\_countries OR ai\_detected\_country IN allowed\_countries OR post\_contains\_allowed\_keywords \== TRUE ) AND ai\_confidence \>= 0.6 AND is\_hiring \== TRUE

THEN: ACCEPT

ELSE: REJECT

---

## **8\. Hard Rejection Rule**

Immediately reject if:

* Location is NOT in allowed list  
* Location is unknown AND confidence \< 0.6

No exceptions.

---

## **9\. Telegram Alert System**

Send only accepted posts:

Message format:

🚨 New Hiring Lead

Role: {Detected Role}  
 Location: {Country}

Post: {First 200 characters}

Link: {Post URL}

---

## **10\. Scheduler**

Run every 45 minutes using:

* cron (Linux)  
* Task Scheduler (Windows)

---

## **11\. Optional Scoring System (Recommended)**

Assign scores:

* USA / Canada → \+2  
* UK → \+2  
* Western Europe → \+1  
* Others → REJECT

Only send alerts if: score ≥ 2

---

## **12\. Tech Stack**

* Scraping: Playwright  
* AI: OpenAI API or Claude API  
* Storage: SQLite / JSON  
* Alerts: Telegram Bot API  
* Scheduler: cron

---

## **Final Outcome**

System delivers ONLY high-quality hiring posts from:

* US  
* UK  
* Canada  
* Europe

All other regions are completely filtered out.

