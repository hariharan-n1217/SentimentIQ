import sys, os, re
sys.path.insert(0, os.path.abspath("."))
from app import create_app

app = create_app()
endpoints = {rule.endpoint for rule in app.url_map.iter_rules()}
endpoints.add("static")

print(f"Total registered endpoints: {len(endpoints)}")

url_pattern = re.compile(r"url_for\(\s*['\"]([^'\"]+)['\"]")

unresolved = []
checked = 0

# Check templates
for root, dirs, files in os.walk("app/templates"):
    for file in files:
        if file.endswith((".html", ".j2", ".jinja2")):
            path = os.path.join(root, file)
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            matches = url_pattern.findall(content)
            for ep in matches:
                checked += 1
                if ep not in endpoints:
                    unresolved.append((path, ep))

# Check python files
for root, dirs, files in os.walk("app"):
    for file in files:
        if file.endswith(".py"):
            path = os.path.join(root, file)
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            matches = url_pattern.findall(content)
            for ep in matches:
                checked += 1
                if ep not in endpoints:
                    unresolved.append((path, ep))

print(f"Total url_for() calls checked: {checked}")
print(f"Unresolved endpoints count: {len(unresolved)}")
for path, ep in unresolved:
    print(f"  FAILED: {path} -> '{ep}'")

