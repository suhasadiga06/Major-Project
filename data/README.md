# data/

Generated artifacts — **git-ignored** except the `.gitkeep` files (see `.gitignore`).

| Path | Content |
|---|---|
| `gridshield.db` | SQLite — incidents, stage verdicts, attack-run labels |
| `normal/<date>/frames_*.parquet` | feature-frame stream recorded during normal operation |
| `attacks/<date>/frames_*.parquet` | feature-frame stream recorded during attack runs |

Set `storage.run_label` in `ids/config.yaml` to `normal` or `attacks` for the
session so frames land in the right subtree.

A cleaned, labelled subset may later be published as the project's dataset
contribution — keep raw captures here until then.
