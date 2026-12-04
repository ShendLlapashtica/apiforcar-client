# Publishing

The GitHub repository is public. The npm and PyPI packages are **not published yet**:
those two steps need the owner's own logins. Run them from this directory.

Before publishing, check the tests and that the names are still free:

```bash
cd js && npm install && npm test && cd ..
cd python && python -m unittest discover -s tests && cd ..
npm view apiforcar-client name        # "404 Not Found" means it is free
python -m pip index versions apiforcar-client   # "No matching distribution" means it is free
```

## 1. npm

```bash
npm login                 # one-time, opens a browser
cd js && npm publish --access public
```

`prepublishOnly` rebuilds `dist/` first, so there is no stale-build risk.

## 2. PyPI

```bash
python -m pip install --upgrade build twine
cd python && python -m build && python -m twine upload dist/*
```

Username is `__token__`; the password is an API token from
<https://pypi.org/manage/account/token/>.

## 3. Tell the site about them

Once both are live, add install lines to the docs page on apiforcar.com and
link both registry pages. Registry pages linking to you is half the value;
you linking back closes the loop and tells Google the three pages are one
product.

---

## Before a later release

- The version is `0.1.0` in three places: `js/package.json`,
  `python/pyproject.toml` and `python/apiforcar_client/client.py`. Bump all
  three together.
- The types were written from <https://www.apiforcar.com/openapi.json>. When
  that document changes — a new parameter, a declared response schema for
  `/cars`, `/{cc}/listing`, `/{cc}/makes`, `/{cc}/models`, `/fx` or `/health`
  — update `js/src/index.ts` and `python/apiforcar_client/client.py` to match
  and nothing more.
- The READMEs say "100 requests a day" for the free tier. If the pricing page
  changes, change the three READMEs.
