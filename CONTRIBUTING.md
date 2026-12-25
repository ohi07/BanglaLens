# Contributing to BanglaLens

[Browse open issues](https://github.com/ohi07/BanglaLens/issues) and check for an existing pull request. If you want a starting point, try one of these tasks.

[Count matching lines across pages](https://github.com/ohi07/BanglaLens/issues/2) · [Add a fictional Bengali search case](docs/search.md#add-a-case)

1. Fork the repository and clone your fork. From its root run `git switch -c fix/short-description`.
2. Follow the [setup instructions](README.md#native-setup). Skip cloning a second time.
3. Make one focused change. For a bug, include a failing example that passes after the fix.
4. Run the checks below. Push your branch with `git push -u origin HEAD` and open a pull request against `ohi07/BanglaLens:main`. Link the issue and explain how to verify the change.

## Local checks

After native setup, activate the virtual environment in a new shell at the repository root.

```sh
source .venv/bin/activate
export TESSDATA_PREFIX="$PWD/.tessdata"
npm --prefix web test
npm --prefix web run build
python -m pytest -q
```

For UI changes, extract the **Invoice** sample. Check that **Tables** contains Notebook and Marker, search for `ধন্যবাদ` under **Text**, then clear the search. Check narrow and wide layouts.

## Where to start

- `web/src/main.jsx` handles the document workspace. Search logic lives in `web/src/search.js`.
- `backend/main.py` exposes the local API.
- `tests/test_document.py` checks field extraction, masking and exports.

Keep examples synthetic and preserve local processing. Contributions follow the [MIT license](LICENSE).

## Community

Use fictional documents only. Remove personal data from screenshots, extracted text, file names and metadata. See our [code of conduct](CODE_OF_CONDUCT.md).
