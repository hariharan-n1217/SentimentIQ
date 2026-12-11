# SentimentIQ — Text Sentiment Analysis System
### Final Year Project | Python · Flask · Machine Learning · MySQL

---

## Project Overview

**SentimentIQ** is a production-grade, end-to-end Text Sentiment Analysis System built with Python, Flask, and Machine Learning. It allows businesses to collect, process, and analyse customer reviews using a TF-IDF + Logistic Regression NLP pipeline, providing a rich analytics dashboard for managers.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.10+, Flask 3.0, SQLAlchemy 2.0 |
| Database | MySQL 8.0+ (via PyMySQL) |
| ML / NLP | Scikit-learn, NLTK (TF-IDF, LogReg, NB, SVM) |
| Frontend | HTML5, CSS3, Vanilla JS, Chart.js, FontAwesome |
| Reports | FPDF2 (PDF), CSV export |

---

## Project Structure

```
semantic-q/
├── app.py                        # Flask entry point
├── model_trainer.py              # Standalone ML trainer script
├── requirements.txt              # Python dependencies
├── schema.sql                    # MySQL DDL scripts
├── .env                          # Environment config (edit before running)
├── data/                         # Place custom training CSV here
└── app/
    ├── __init__.py               # App factory (create_app)
    ├── models.py                 # SQLAlchemy ORM models
    ├── ml/
    │   ├── preprocessor.py       # NLP text cleaning pipeline
    │   ├── sentiment_engine.py   # ML inference engine
    │   ├── aspect_detector.py    # Problem detector (keyword mining)
    │   └── sentiment_model.pkl   # Serialised trained model (auto-generated)
    ├── routes/
    │   ├── auth.py               # Login / Register / Logout
    │   ├── admin.py              # Admin panel (products, users)
    │   ├── user.py               # Review submission & bulk upload
    │   ├── dashboard.py          # Analytics dashboard & reports
    │   └── api.py                # REST JSON API
    ├── utils/
    │   └── report_generator.py   # PDF & CSV report builder
    ├── static/
    │   ├── css/style.css         # Master stylesheet (Crimson & White)
    │   ├── js/                   # (optional custom JS)
    │   ├── images/               # Static images & sample CSV
    │   ├── uploads/              # Product images & uploaded files
    │   └── reports/              # Generated PDF/CSV reports
    └── templates/
        ├── base.html             # Master Jinja2 layout
        ├── auth/                 # login.html, register.html
        ├── admin/                # dashboard, products, users, reviews
        ├── user/                 # home, submit_review, bulk_upload, my_reviews
        └── dashboard/            # index (analytics), compare
```

---

## Quick Setup Guide

### Step 1 — Prerequisites

- Python 3.10 or higher
- MySQL 8.0 or higher (running locally)
- pip (Python package manager)

### Step 2 — Clone / Extract Project

```bash
cd C:\Users\ELCOT\Documents\semantic-q
```

### Step 3 — Create Virtual Environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### Step 4 — Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 5 — Configure Database

1. Open MySQL Workbench or any MySQL client.
2. Run the schema script:
   ```sql
   source C:/Users/ELCOT/Documents/semantic-q/schema.sql;
   ```
   *Or use MySQL Workbench → File → Run SQL Script*

3. Edit `.env` to match your MySQL credentials:
   ```
   DATABASE_URL=mysql+pymysql://YOUR_USER:YOUR_PASSWORD@localhost/sentiment_db
   ```

### Step 6 — Train the ML Model (Optional but Recommended)

```bash
# Train with built-in sample data
python model_trainer.py

# Train with your own CSV (must have 'text' and 'label' columns)
python model_trainer.py --csv data/my_reviews.csv --model logreg

# Available models: logreg | nb | svm
```
> The model auto-trains itself on first startup if no `.pkl` file is found.

### Step 7 — Run the Application

```bash
python app.py
```

Open your browser → **http://localhost:5000**

---

## Default Login Credentials

| Role | Username | Password |
|---|---|---|
| **Admin** | `admin` | `Admin@1234` |
| **Manager** | `manager` | `Manager@1234` |

> ⚠ Change these immediately in a production environment!

---

## Module Guide

### Module 1 — Authentication
- `/auth/login` — Login with username or email
- `/auth/register` — Create account (User / Manager role)
- `/auth/logout` — End session

### Module 2 — Review Input
- `/user/submit-review` — Single review with live AI prediction
- `/user/bulk-upload` — CSV/Excel drag-and-drop batch upload
- `/user/my-reviews` — View your review history

### Module 3 — NLP Pipeline
Auto-applied on every review. Pipeline steps:
1. Remove URLs, HTML tags, emojis
2. Lowercase + Unicode normalisation
3. Fix repeated characters ("goooood" → "good")
4. Remove numbers & punctuation
5. Tokenise (NLTK word_tokenize)
6. Remove stopwords (negation-preserving)
7. Lemmatise (WordNet)

### Module 4 — ML Sentiment Classification
- **Vectoriser:** TF-IDF (1-2 ngrams, 15,000 features, sublinear TF)
- **Classifier:** Logistic Regression (multinomial, L2)
- **Output:** Positive / Negative / Neutral + individual confidence %

### Module 5 — Analytics Dashboard
- `/dashboard/` — Select product → see Pie & Bar charts
- `/dashboard/compare?p1=ID&p2=ID` — Side-by-side comparison
- Critical Alert banner fires when negative > 35%
- Aspect Problem Detector mines 12 issue categories
- PDF & CSV reports downloadable from dashboard

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/predict` | Predict sentiment for `{"text": "..."}` |
| GET | `/api/product/<id>/stats` | JSON sentiment stats + trend |
| GET | `/api/product/<id>/problems` | Aspect problem analysis |
| GET | `/api/compare/<p1>/<p2>` | Side-by-side comparison JSON |

---

## Bulk Upload CSV Format

```csv
text,rating,name
"Great product, battery life is amazing",5,Alice
"Screen cracked after 2 days",1,Bob
"Average product, nothing special",3,Charlie
```

**Required column:** `text` (or `review`, `comment`, `feedback`)
**Optional columns:** `rating` (1-5), `name` (reviewer name)

---

## Troubleshooting

| Issue | Fix |
|---|---|
| `ModuleNotFoundError: nltk` | Run `pip install -r requirements.txt` |
| NLTK download fails | Run `python -c "import nltk; nltk.download('all')"` |
| MySQL connection error | Check `.env` credentials and ensure MySQL is running |
| Model not found | Run `python model_trainer.py` to generate `sentiment_model.pkl` |
| Port 5000 in use | Change port in `app.py`: `flask_app.run(port=5001)` |

---

## Sample Training Data

Place a `reviews.csv` in the `data/` folder with this format:

```csv
text,label
"Excellent product, highly recommend",positive
"Terrible quality, broke after a week",negative
"Decent product, nothing special",neutral
```

Then retrain: `python model_trainer.py --csv data/reviews.csv`

---

*Built for Final Year Project — SentimentIQ v1.0*
