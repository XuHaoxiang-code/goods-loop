# goods-loop — Campus Second-Hand Goods Recommender

An end-to-end recommendation experiment for a campus second-hand marketplace. Starting from raw, deliberately-dirty CSVs, it runs the full pipeline: **data quality check → cleaning → train/test split → user/item profiling → rating matrix → similarity → content-based recommendation + collaborative filtering + cold-start fallback → merging → evaluation → visualization → DB ingestion → Web UI**. It also ships a **user registration / login** gate — only logged-in users can view recommendations and item details.

> Coursework personal info (replace with your own):
> - Name: TODO
> - Student ID: TODO
> - Class: TODO

[简体中文说明见 README.md](README.md)

## Environment & Dependencies

| Item | Requirement |
| --- | --- |
| Python | 3.12 (see `.python-version`; `pyproject.toml` requires `>=3.12`) |
| Package manager | [uv](https://docs.astral.sh/uv/) — pip is not used |
| Runtime deps | `pandas`, `numpy`, `matplotlib`, `pyyaml`, `jinja2`, `fastapi`, `uvicorn`, `python-multipart`, `itsdangerous` (see `pyproject.toml`) |
| Dev deps | `pytest`, `ruff`, `httpx` (`--group dev`) |
| Config | Column names, paths, `TOP_N`, `NEIGHBOR_K`, web host/port, session secret and registration rules all live in `config.yaml` — nothing is hard-coded. |

```bash
uv sync --group dev       # install all deps (incl. dev)
uv run ruff check src/    # lint
uv run ruff format src/   # format
```

> For production, override the dev session secret via the environment variable `GOODS_LOOP_SESSION_SECRET`.

## Data

Three UTF-8 CSVs in `data/raw/` (header row first), synthetic mock data with no real personal information:

| File | Columns |
| --- | --- |
| `users.csv` | `user_id, name, college, dorm_building, grade` |
| `items.csv` | `item_id, title, category, price_orig, tags, published_at` |
| `ratings.csv` | `rating_id, user_id, item_id, rating, behavior, created_at` |

Current scale (actual counts, see `report/quality.md`):

| Table | Raw rows | Cleaned rows |
| --- | ---: | ---: |
| users | 312 | 310 |
| items | 522 | 520 |
| ratings | 9014 | 8997 |

Notes:
- Raw data intentionally injects missing values, duplicates, out-of-range values, inconsistent formatting and orphan references, to exercise the quality-check and cleaning modules.
- `items.csv` uses **realistic campus second-hand item names** across 8 categories (textbooks, electronics, apparel, sports, daily goods, beauty, stationery, appliances) with category-appropriate prices that float around a typical second-hand price; `title + tags` together serve as the item description. `item_id` is only an internal primary key / route parameter and is never shown to the user.
- Regenerate mock data: `uv run python scratch/gen_raw_data.py`. To use real data, just re-run `src/main.py`.

## Pipeline

Split first, then train — no data leakage. `src/main.py` runs everything in one command:

| # | Step | Module | Output |
| --- | --- | --- | --- |
| 1 | Load raw data | `src/load.py` | three tables + overview |
| 2 | Quality check | `src/quality.py` | `report/quality.md` |
| 3 | Clean & persist | `src/clean.py` | `data/clean/*_clean.csv` |
| 4 | Train/test split | `src/metrics.py` | `data/clean/train.csv`, `test.csv` |
| 5 | User profile, item tag split & profile | `src/profile.py` | `user_profile.csv`, `item_tags.csv`, `item_profile.csv` |
| 6 | Rating matrix & fill rate | `src/matrix.py` | `data/clean/rating_matrix.csv` |
| 7 | User cosine similarity + KNN | `src/similarity.py` | `data/clean/user_sim.csv` |
| 8 | Item Jaccard similarity | `src/similarity.py` | `data/clean/item_sim.csv` |
| 9 | Content-based recommendation | `src/content.py` | `data/clean/content_topn.csv` |
| 10 | Collaborative filtering | `src/usercf.py` | `data/clean/cf_topn.csv` |
| 11 | Cold-start fallback (popular items) | `src/usercf.py` | merged into recommendations |
| 12 | Merge two routes + reasons | `src/merge.py` | `data/clean/recommendations.csv` |
| 13 | Metrics & comparison | `src/metrics.py` | `report/metrics.csv`, `report/compare.md` |
| 14 | Charts | `src/charts.py` | `report/figures/*.png` |
| 15 | Build & ingest DB | `src/db.py` + `schema.sql` | `report/rec.db` |
| 16 | Web UI (login required) | `src/web.py` + `templates/` | `/login`, `/register`, `/mine`, `/item` |
| — | User register / login / session | `src/auth.py` | `accounts` table (`schema.sql`) |
| — | One-shot entry | `src/main.py` | CSV → web page in one command |

## User Module (Register / Login Gate)

- `src/auth.py` handles password hashing, account read/write, input validation and session read/write. Passwords are stored hashed with **PBKDF2-HMAC-SHA256 + a per-account salt** — never in plaintext.
- The `accounts` table is **independent** of the recommendation dataset's `users` table: an account is only a "login gate"; after logging in you still pick `U0001~Uxxxx` from a dropdown to view that dataset user's recommendations.
- `src/web.py` uses `SessionMiddleware` (signed cookie). `/mine` and `/item` require login; unauthenticated requests get a 303 redirect to `/login`. Registering auto-logs you in.
- Routes: `GET /` (→ `/mine`), `GET/POST /login`, `GET/POST /register`, `GET /logout`, `GET /mine`, `GET /item`.

## Evaluation

Two-route comparison on the test set (300 users with high-score records), see `report/compare.md` / `report/metrics.csv`:

| Method | Precision@10 | Recall@10 | Coverage | Hits | Users evaluated |
| --- | ---: | ---: | ---: | ---: | ---: |
| content | 0.0023 | 0.0233 | 0.6981 | 7 | 300 |
| usercf | 0.0020 | 0.0200 | 0.9019 | 6 | 300 |

Content-based leads on precision and recall; collaborative filtering has higher coverage (friendlier to long-tail items). The final system merges both routes and falls back to popular items for cold-start users.

- Rating matrix: 300 users × 500 items, fill rate 5.80% (sparsity 94.20%).
- Merged recommendations: 310 users, 3100 rows (`data/clean/recommendations.csv`).
- Charts: `report/figures/` (rating distribution, top categories, matrix heatmap, route comparison).
- Database: `report/rec.db` (`users`, `items`, `ratings`, `recommendations`, `accounts`).

## Project Structure

```
goods-loop/
├── config.yaml            # all config: paths / columns / recommend params / web / session / auth rules
├── schema.sql             # DB schema (incl. accounts table)
├── src/                   # experiment modules (flat layout, not an installable package)
│   ├── main.py            # one-shot entry (supports --no-server)
│   ├── load.py quality.py clean.py metrics.py
│   ├── profile.py matrix.py similarity.py
│   ├── content.py usercf.py merge.py
│   ├── charts.py db.py
│   ├── web.py             # FastAPI app + routes + login gate
│   └── auth.py            # register / login / password hashing / session
├── templates/             # Jinja2 templates (mine / item / login / register)
├── static/                # style.css
├── data/
│   ├── raw/               # raw CSVs (mock data, regenerable via scratch/gen_raw_data.py)
│   └── clean/             # cleaned & intermediate outputs (gitignored, generated at runtime)
├── report/                # quality report / metrics / comparison / charts / rec.db
├── scratch/               # one-off scripts (gen_raw_data.py, not part of mainline)
└── tests/                 # pytest suite (74 tests)
```

## Reproduce

```bash
# 1. Install deps
uv sync --group dev

# 2. Make sure data/raw/ has users.csv, items.csv, ratings.csv
#    (mock data is included; regenerate with: uv run python scratch/gen_raw_data.py)

# 3. One command: check → clean → split → profile → matrix → similarity
#    → two-route recommend + fallback → merge → metrics → charts → ingest → serve
uv run python src/main.py
#    offline only, no server (for tests / CI):
#    uv run python src/main.py --no-server

# 4. Open in browser (register / login first)
#    http://127.0.0.1:8000/          → redirects to /mine
#    http://127.0.0.1:8000/login      login
#    http://127.0.0.1:8000/register   register (auto-login on success)
#    http://127.0.0.1:8000/mine       my recommendations (switch dataset user)
#    http://127.0.0.1:8000/item       item detail

# 5. Reports
#    report/quality.md  metrics.csv  compare.md  decision.md  defense.md  errors.md
```

> Sanity check: delete `data/clean/` and `report/rec.db`, then re-run step 3 — it must still reach the web page end-to-end.

## Tests

```bash
uv run pytest            # run all 74 tests
uv run pytest tests/ -q  # quiet output
```

Tests cover loading, quality check, cleaning, splitting, profiling, matrix, similarity, content recommendation, collaborative filtering, merging, metrics, charts, DB ingestion, the auth module, and rendering/login-gate behavior of the `/mine` and `/item` pages.
