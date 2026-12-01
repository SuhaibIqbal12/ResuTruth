"""Scan a release source tree without printing matched credentials or content."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
IGNORE = {'.git','node_modules','.next','.venv','__pycache__','.pytest_cache','test-results','playwright-report','pdf-assets'}
PATTERNS = [r'(?<![\w-])gsk_[A-Za-z0-9]{30,}',r'AIza[0-9A-Za-z_-]{30,}',r'rzp_live_[A-Za-z0-9]{10,}',r'sb_secret_[A-Za-z0-9_-]{25,}',r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',r'(?<![\w])eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{20,}']
failures=[]
for path in ROOT.rglob('*'):
    if not path.is_file() or any(part in IGNORE for part in path.relative_to(ROOT).parts):continue
    if path.name.startswith('.env') and path.name!='.env.example':
        failures.append((str(path.relative_to(ROOT)),'private environment file present; exclude before publishing'))
        continue
    if path.name=='audit_source.py':continue # Scanner regex literals aren't credentials.
    try: text=path.read_text()
    except (UnicodeError,OSError):continue
    if any(re.search(pattern,text) for pattern in PATTERNS):failures.append((str(path.relative_to(ROOT)),'potential credential pattern; inspect privately'))
for name,reason in failures:print(f'{name}: {reason}')
print('Source credential-pattern scan:', 'FAIL' if failures else 'PASS')
print('Scope: present source files only; this does not audit unavailable git history, hosting logs or third-party systems.')
sys.exit(bool(failures))
