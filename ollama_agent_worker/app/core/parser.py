import re
from typing import List, Tuple
BLOCK_RE = re.compile(r"```(?P<lang>[a-zA-Z0-9_-]*)\s*\n(?P<code>.*?)(?:\n)```", re.DOTALL|re.MULTILINE)
def extract_code_blocks(text: str) -> List[Tuple[str, str]]:
    out=[]; 
    if not text: return out
    for m in BLOCK_RE.finditer(text):
        lang=(m.group('lang') or '').strip().lower()
        code=(m.group('code') or '').strip()
        if code: out.append((lang, code))
    return out
