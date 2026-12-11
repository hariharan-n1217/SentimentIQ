import sys, os
sys.path.insert(0, os.path.abspath("."))
from app import create_app, db
from app.models import User, Product, Category, Review, AspectKeyword, Report
from flask_wtf.csrf import CSRFProtect

app = create_app()

print("=== BLUEPRINTS ===")
for name, bp in app.blueprints.items():
    print(f"  {name}: url_prefix={bp.url_prefix}")

print("\n=== URL MAP (ENDPOINTS) ===")
for rule in sorted(app.url_map.iter_rules(), key=lambda r: r.rule):
    methods = [m for m in rule.methods if m not in ("HEAD", "OPTIONS")]
    print(f"  {rule.rule:45} -> {rule.endpoint} {methods}")

print("\n=== CSRF CONFIG ===")
print("  WTF_CSRF_ENABLED in config:", app.config.get("WTF_CSRF_ENABLED"))
print("  CSRF extensions:", [k for k in app.extensions.keys() if "csrf" in k.lower()])

print("\n=== DATABASE MODELS COLUMNS ===")
for model in [User, Category, Product, Review, AspectKeyword, Report]:
    cols = [c.name for c in model.__table__.columns]
    print(f"  {model.__name__} ({model.__tablename__}): {', '.join(cols)}")
