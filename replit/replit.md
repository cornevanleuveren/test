# Build "Like this, but…" on Aspected

Instructions for an AI coding agent (Replit Agent, or any agent that builds web apps). A person pasted this because they want a small web app on their own data, built on Aspected.

Aspected is an aspect database. Each column of a table becomes an aspect (meaning, a number, a category) with its own weight. A search can name only some aspects, can change the weights per question, and every result says how far it is on each aspect. A vector database gives one distance and no reason.

Everything below was run against Aspected 0.4.0. Use these calls as written. Do not invent endpoints or fields: Aspected answers an unknown field with HTTP 400.

## What to build

One web app, three screens. Keep it plain and fast: no login, no database of your own. Aspected holds all the data, so every dataset page works from its link alone.

1. **Start.** A box to drop a CSV file, and three example datasets to open with one click:
   - Supermarket products: `EXAMPLES/products.csv`
   - Songs: `EXAMPLES/songs.csv`
   - Support questions: `EXAMPLES/support-questions.csv`

   `EXAMPLES` is `https://raw.githubusercontent.com/cornevanleuveren/test/ccr-b12ce70c-besb3p/replit/data`. An example is handled exactly like an upload: the server downloads the file and goes on from there. The examples are already indexed, so they open at once (see "Index name").
2. **Aspects.** After a new file: the table of proposed aspects (column, type, range or values, on or off). The person can switch columns off, then presses Build. Show progress while rows upload.
3. **Explore**, at `/d/<index name>`, a link that can be shared:
   - a search box (only if the index has a `text` aspect) and a list of rows;
   - click a row to make it the seed: "Like **<title>**, but…";
   - per number aspect two buttons, less and more; per aspect a weight slider (0 to 3, start at 1) and a switch to leave the aspect open;
   - ten results, each with its title, its image if there is one, the values that differ from the seed, and one small bar per aspect for its distance (0 to 2). The bars are the point of the demo: they are the reason for each result;
   - every change of a button, slider or switch asks again and the list updates.

Call Aspected only from the server. The browser never sees the key.

## Connection

Two secrets, already set in this project: `ASPECTED_URL` (no trailing slash) and `ASPECTED_API_KEY`. Send `Authorization: Bearer <ASPECTED_API_KEY>` and `Content-Type: application/json` on every call. Every answer is JSON with `"status": "OK"` or an `"error"` text; show that text to the person when a call fails.

## From CSV to aspects

Read the file as UTF-8 (drop a BOM), detect the delimiter (`,` `;` tab `|`), take the first 2,000 rows. A value is empty when it is blank or one of `na`, `n/a`, `nan`, `null`, `none`, `-`, `?`. Per column, on its filled values:

| Test, in this order | Becomes |
|---|---|
| under half the rows filled, or one distinct value | skipped |
| 80% start with `http` | skipped; the first such column is the image |
| 95% parse as numbers | a `number` aspect; skipped if it is a row number (all distinct whole numbers in sequence) or is named `id` |
| at most 100 distinct values, and at most half as many distinct values as rows | an `enum` aspect |
| anything else, unless it is an id (all distinct, no spaces) or over 20% digits | a text column |

The first three text columns are joined with `". "` into one `text` aspect (at most 400 characters). The first text column is the row's title. Keep at most 12 number and enum aspects, in column order. An aspect's name is the column name in lower case with every other character replaced by `_`.

## Index name

`csv-` followed by the first 10 hex characters of the SHA-1 of the file's bytes. Before building, ask `GET /indexes/<name>/docs?limit=1`: if it answers 200 and `total` equals the number of rows, the index is there. Skip the Aspects screen and go straight to Explore. This is why the examples open at once, and why the same file uploaded twice is not built twice.

## Create the index

```
PUT /indexes/csv-2a653df4bd
{"idSize": 32,
 "hnsw": {"maxStoreSize": 4000},
 "schema": [
  {"name": "text",   "type": "text",   "path": "$.text",   "multiplier": 1.5, "settings": {"model": "nomic-embed-text-v1.5.f16.gguf"}},
  {"name": "genre",  "type": "enum",   "path": "$.genre",  "multiplier": 10,  "settings": {"values": ["pop", "rock", "unknown"], "maxValuesPerRadial": 1}},
  {"name": "energy", "type": "number", "path": "$.energy", "multiplier": 10,  "settings": {"min": 0.02, "max": 1.43}}
 ]}
```

- **Multipliers** as shown: 1.5 for text, 10 for the others. With equal multipliers the text aspect outweighs everything else.
- **Number range:** `min` is the smallest value in the data, `max` is `min + 1.5 × (largest − smallest)`. A number's distance rises up to two thirds of the range and falls after that, so the range must be wider than the data.
- **Enum:** list every value that occurs, plus `"unknown"` when the column has empty cells. Always set `"maxValuesPerRadial": 1`; without it the values lie on a line and some categories count as closer than others.

## Upload the rows

```
POST /indexes/csv-2a653df4bd/docs
{"data": [
  {"id": "r00000", "doc": {"text": "Smells Like Teen Spirit. Nirvana. grunge, rock", "genre": "rock", "energy": 0.93,
                           "_title": "Smells Like Teen Spirit", "_image": "https://…", "_row": {"title": "Smells Like Teen Spirit", "artist": "Nirvana", "…": "…"}}}
]}
```

100 rows per call. The id is `r` and the row number in five digits. Fields that are not aspects (`_title`, `_image`, `_row` with the whole original row) are stored and come back with the document, which is how the app shows a row without keeping the file.

**Every document needs a valid value for every aspect, or the whole batch is refused with HTTP 400.** So before sending:
- an empty number becomes the column's median; an empty category becomes `"unknown"`; an empty text becomes `"-"`;
- numbers are JSON numbers, never strings;
- a number stays inside the data's smallest and largest value;
- an enum value is exactly one of the listed values.

Uploading embeds the text, which takes about 50 ms per row. Show progress per batch.

## Read

- `GET /indexes/<name>` gives the schema back (`data.schema`): aspect names, types, `min`, `max`, `values`. Build the Explore screen from this, not from memory. The data's own largest value of a number is `min + (max − min) / 1.5`.
- `GET /indexes/<name>/docs?limit=12&page=1` lists rows; `total` is the row count.
- `GET /indexes/<name>/docs/r00000` gives one row.

Both answers carry a long `vector` per row. Drop it on the server; never send it to the browser.

## Search

```
POST /indexes/csv-2a653df4bd/search
{"k": 60,
 "query":   {"text": "Smells Like Teen Spirit. Nirvana. grunge, rock", "genre": "rock", "energy": 0.68},
 "weights": {"energy": 2, "text": 0.5},
 "withExplanation": true}
```

- `query` names aspects and the value wanted. **An aspect left out does not count at all.** That is how "leave this aspect open" works.
- `weights` is optional and per question: 1 is the index's own weight, 2 counts double, 0 switches the aspect off. Only aspects of the index may be named.
- A number in the query must lie between `min` and `max`; an enum value must be one of the list.
- The answer is `data`: hits from nearest to furthest, each `{"id", "distance", "explanation": [{"name", "value", "distance"}]}`. `value` is the hit's own value for that aspect. `distance` per aspect runs from 0 (same) to 2 (opposite) and is present only for aspects named in the query. The stored row is not in the hit: fetch the ten you show with `GET …/docs/<id>`.

**The search box:** `{"k": 12, "query": {"text": "<what the person typed>"}}`.

**Like this, but…:** fetch the seed row and put its own value for every aspect in the query. Then:
- open: leave the aspect out;
- less or more: move the number a quarter of the data's span (largest − smallest) down or up, and keep it inside smallest and largest;
- ask `k: 60`, drop the seed itself, and keep only hits whose value really went the asked way (compare `explanation[].value` with the seed's). Aspected ranks; the app checks the direction. Show the first ten;
- when the seed already has the smallest value, disable "less" (and "more" at the largest).

## Check before you say it is done

1. Open the Songs example. It must open at once, without building.
2. Click "Smells Like Teen Spirit", press less on energy. Every result has lower energy than 0.93, and each shows its bars.
3. Switch `text` to open. The results change to songs of other artists.
4. Upload a small CSV of your own (20 rows, one text column, one number, one category). It builds, and its `/d/…` link opens in a new tab.

## If something fails

- `Maximum number of indexes reached`: the server runs without a license. Tell the person; do not delete other indexes.
- HTTP 400 on upload: the message names the row and the aspect. One of the four rules under "Upload the rows" was broken.
- HTTP 401: the key is missing or wrong. Check the two secrets.
- Documentation: https://docs.aspected.com
