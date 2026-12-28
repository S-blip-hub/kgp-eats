# KGP Eats

[![Tests](https://github.com/S-blip-hub/kgp-eats/actions/workflows/tests.yml/badge.svg)](https://github.com/S-blip-hub/kgp-eats/actions/workflows/tests.yml)

A website for finding a place to eat on the IIT Kharagpur campus: browse 24 eateries, open a menu, leave a comment, or manage your own eatery.

I first worked on this brief as an Associate Development Member of the Developers' Society, IIT Kharagpur, where it was the web development task in summer 2023. This repository is a fresh version written in December 2026.

**Try it:** [s-blip-hub.github.io/kgp-eats](https://s-blip-hub.github.io/kgp-eats/) runs in the browser; accounts and comments there stay on your own device.

![Home page](design/screenshot.png)

| Brief | How it is done |
|---|---|
| List of eateries with name, location and image | `docs/`: cards with search, area and price filters; the pictures are drawn in code |
| Menu and details page | One page per eatery with menu, price level and rating |
| Data in a database, fetched by the front end | SQLite behind a FastAPI service (`server/`) |
| Comments | One comment and rating per person per eatery; you can delete your own |
| Owner and customer profiles | Owners add eateries, edit only their own menus and see a ratings summary; they cannot rate themselves |
| Extra: "cheap paratha near Nalanda" | Search by words and by meaning finds the closest eateries; an optional language model chooses among them and can only return places it was shown |

**Stack:** Python, FastAPI, SQLite, JavaScript, HTML, CSS, pytest.

## Run it

```bash
pip install -r requirements.txt
uvicorn server.app:app --reload      # open http://127.0.0.1:8000
python -m pytest                     # 7 tests
```

Opening `docs/` on a plain web server runs a demo that keeps accounts and comments in your browser. To use a language model for suggestions, set `LLM_BASE_URL`, `LLM_MODEL` and, for hosted services, `LLM_API_KEY`.

## Smart search

`server/suggest.py` finds eateries in two steps, the pattern usually called retrieval-augmented generation (RAG):

1. **Retrieve.** Each eatery is scored on shared words and on meaning, using small sentence embeddings (WordLlama) that run on a CPU. Without a language model, anything below a cut-off is dropped, so nonsense returns nothing.
2. **Choose.** If a language model is configured, it sees the closest twelve, picks up to three and gives a reason. A place that was not on the list is discarded, and if the model fails the search results are used.

`python -m eval.evaluate` scores this on 60 labelled requests. I used 20 to choose the settings; these are the other 40:

| Method | First pick suits | One of three suits |
|---|---|---|
| Words only | 65% (26) | 72.5% (29) |
| Words + meaning | 70% (28) | 77.5% (31) |
| Words + meaning, then Qwen 2.5 7B chooses | 87.5% (35) | 87.5% (35) |
| Words + meaning, then Llama 3.1 8B chooses | **92.5% (37)** | **92.5% (37)** |

Both models are open source and ran on a free Colab T4 GPU. On the 20 development requests the scores were 75%, 75%, 85% and 95%. I wrote the requests myself, so they are a check on the code and not a record of real users. Search alone misses a different word for the same dish ("dumplings" for momos), which the model fixes. Dishes the listings do not mention still fail, since most menus have one or two entries.

## Notes on safety

Passwords are hashed with scrypt and a random salt, session tokens are stored only as hashes and expire after a week, every query is parameterised, and text from users is escaped before it is shown.

## Data

Names, places and descriptions come from the KGP Freshers' Repo 2025 and iitkgp.ac.in, named in `docs/seed.json`. They may be out of date. Prices are blank because I found no reliable source; owners can add them.

## Other society exercises

`society-tasks/git` has the five exercises from the society's Git workshop (branches, syncing a fork, revert, reset, interactive rebase) as one script that checks each result.

`design/` holds the low-fidelity wireframe and a certificate template, two of the society's design exercises, as SVG files that open in Figma.

## Author

Shrey Singh, B.Arch, IIT Kharagpur. MIT licence.
