# Aspected on Replit: the demo

Paste one prompt into Replit Agent and get a "Like this, but…" page on your own CSV: Aspected proposes the
aspects, Replit builds the page and the connection. Made for Rikkert's talk with Replit (2026-12-03).

| file | what |
|---|---|
| [replit.md](replit.md) | The prompt for Replit Agent. Every call in it was run against Aspected 0.4.0. |
| [data/](data/) | The three examples, 2,000 rows each. |
| [reference.py](reference.py) | The prompt's rules in code. Loads the examples onto the demo server and asks a question from the command line. |
| [deploy/](deploy/) | The demo Aspected for Render: Dockerfile (model baked in) and Blueprint. |

## Before the demo

1. Render: New > Blueprint, this repository, path `replit/deploy/render.yaml`. Enter the license key when asked.
2. Load the examples (about 5 minutes per file on 1 CPU):
   `ASPECTED_URL=https://<service>.onrender.com ASPECTED_API_KEY=<token> python reference.py load data/*.csv`
3. Replit: new project, add the secrets `ASPECTED_URL` and `ASPECTED_API_KEY`, give the Agent this:
   `Build the app described at https://raw.githubusercontent.com/cornevanleuveren/test/ccr-b12ce70c-besb3p/replit/replit.md`
4. Run the four checks at the end of replit.md once before anyone watches.

## What the tests found (Aspected 0.4.0, 2026-12-03)

- Without a license key the server stops at 2 indexes, and every upload is an index. The demo server needs the key.
- 0.4.0 does not start without `ASPECTED_ACCEPT_EULA=true`.
- Weights per question work (`"weights": {"energy": 2}`): 1 is the schema's own multiplier, 0 switches an aspect off.
- A document with one missing, null, out-of-range or unlisted value rejects its whole batch.
- Documents keep fields that are not aspects, and `GET /indexes/{name}/docs/{id}` returns them. So the app needs no storage of its own.
- 2,000 rows with a text aspect: 87 s to index on 4 CPUs. A search with 60 explained hits: 40 ms.

## Data

- `products.csv`: Open Food Facts, via Same but better. Open Database License (ODbL); photos CC BY-SA.
- `songs.csv`: ListenBrainz, AcousticBrainz and MusicBrainz (CC0), via samebutbetter.music; covers from the Cover Art Archive.
- `support-questions.csv`: Banking77 (PolyAI, CC BY 4.0), 26 questions for each of the 77 intents.
