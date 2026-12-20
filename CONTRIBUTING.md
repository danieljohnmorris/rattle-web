# Contributing to `rattle-web`

Follow Rattle Verified Stack engineering rules: plain `.rt` roots only, `<= 1,000 LOC` per crate, zero C / zero FFI axioms / zero `unsafe` pinning, and automated negative mutation guards in `scripts/prove.py` for every proved law.

```bash
python3 scripts/ci_check.py
python3 scripts/prove.py --target arm64-macos --negative
bash scripts/test_web_curl.sh
```
