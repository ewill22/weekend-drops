# Weekend drops

A small, fake-data version of the Guapa record-store new-release check.

The live pipeline reads a music catalog and decides which albums are actually new on a Friday. This project keeps that decision and throws away the live catalog, the network calls, and the store. Every artist is invented. A stranger can run the tests in about a minute.

## The grain

One published row is one album that is new on this Friday.

The identity of an album is `release_group_id`, not the title. Two pressings of the same album share that id. A later album that reuses an old title gets a new id and can still be new.

## What is refused

- A bootleg or promo. Only an official release can be new.
- A compilation, live album, demo, or remix.
- A title that says deluxe, remaster, or anniversary.
- An album already in the store, matched on `release_group_id`.
- A repress whose first release date is more than 10 days before this Friday.
- A "new" album from an artist whose project ended more than 2 years earlier.

A failed read is not a quiet Friday. If the feed or the catalog cannot be read, the count is `unknown` and nothing is published. A zero is published only when the files were read and no album survived.

## See it

From this directory:

```bash
python3 weekend_drops.py
```

That prints the fake Friday of 26 June 2026. Ten feed rows go in. Four albums are new. Six are refused, each with a reason. It then prints a missing file, which comes back as `unknown` and is not a zero.

The check that a wrong count fails:

```bash
python3 -m pip install pytest
python3 -m pytest -q
```

`weekend_drops.py` is the model. `data/` is the fake Friday. `tests/test_weekend_drops.py` is the check.
