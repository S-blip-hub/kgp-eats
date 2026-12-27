# KGP Eats

A website for finding a place to eat on the IIT Kharagpur campus: browse 24 eateries, open a menu, leave a comment, or manage your own eatery.

I first worked on this brief as an Associate Development Member of the Developers' Society, IIT Kharagpur, where it was the web development task in summer 2023. This repository is a fresh version written in December 2026.

![Home page](design/screenshot.png)

| Brief | How it is done |
|---|---|
| List of eateries with name, location and image | `docs/`: cards with search, area and price filters; the pictures are drawn in code |
| Menu and details page | One page per eatery with menu, price level and rating |
| Data in a database, fetched by the front end | SQLite behind a FastAPI service (`server/`) |
| Comments | One comment and rating per person per eatery; you can delete your own |
| Owner and customer profiles | Owners add eateries, edit only their own menus and see a ratings summary; they cannot rate themselves |
| Extra: "cheap paratha near Nalanda" | Search picks the closest eateries; an optional language model chooses among them and can only return places it was shown |

**Stack:** Python, FastAPI, SQLite, JavaScript, HTML, CSS, pytest.

## Run it

```bash
pip install -r requirements.txt
uvicorn server.app:app --reload      # open http://127.0.0.1:8000
python -m pytest                     # 6 tests
```

Opening `docs/` on a plain web server runs a demo that keeps accounts and comments in your browser. To use a language model for suggestions, set `LLM_BASE_URL`, `LLM_MODEL` and, for hosted services, `LLM_API_KEY`.

## Notes on safety

Passwords are hashed with scrypt and a random salt, session tokens are stored only as hashes and expire after a week, every query is parameterised, and text from users is escaped before it is shown.

## Data

Names, places and descriptions come from the KGP Freshers' Repo 2025 and iitkgp.ac.in, named in `docs/seed.json`. They may be out of date. Prices are blank because I found no reliable source; owners can add them.

## Design

`design/` holds the low-fidelity wireframe and a certificate template, two of the society's design exercises, as SVG files that open in Figma.

## Author

Shrey Singh, B.Arch, IIT Kharagpur. MIT licence.
