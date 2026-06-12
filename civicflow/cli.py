# Typer CLI for the CivicFlow pipeline and API server

from __future__ import annotations
import json
from pathlib import Path
from typing import List, Optional
import typer
from rich.console import Console

app = typer.Typer(
    name="civicflow",
    help="CivicFlow: Honolulu permit delay predictor and requirements agent.",
    add_completion=False,
)
# Use ANSI escape codes even on Windows
# Some terminal emulators choke on Rich's legacy console Unicode path
console = Console(force_terminal=True, legacy_windows=False)


def _load_permit_json(permit_file: Optional[Path], json_str: Optional[str]) -> dict:
    try:
        text = permit_file.read_text(encoding="utf-8") if permit_file else (json_str or "")
        permit = json.loads(text)
    except OSError as exc:
        console.print(f"[red]Error:[/red] Could not read permit file: {exc}")
        raise typer.Exit(1)
    except json.JSONDecodeError as exc:
        console.print(f"[red]Error:[/red] Invalid JSON: {exc}")
        raise typer.Exit(1)
    if not isinstance(permit, dict):
        console.print("[red]Error:[/red] Permit JSON must be a JSON object ({...}), not an array or scalar.")
        raise typer.Exit(1)
    return permit


# clean


@app.command(help="Read raw CSV and save clean.parquet.")
def clean(
    src: Path = typer.Option(
        None,
        "--in",
        help="Path to raw permits CSV. Defaults to data/permits_raw.csv",
    ),
    out: Path = typer.Option(
        None,
        "--out",
        help="Output parquet path. Defaults to models/clean.parquet",
    ),
    keep_pending: bool = typer.Option(
        False,
        "--keep-pending",
        help="Keep rows without an issuedate (default: drop them).",
    ),
) -> None:
    from civicflow.cleaning import load_and_clean
    from civicflow.config import MODELS_DIR, CLEAN_PARQUET, RAW_CSV

    csv_path = src or RAW_CSV
    out_path = out or CLEAN_PARQUET

    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    console.print(f"[bold cyan]CivicFlow: clean[/bold cyan]")
    console.print(f"  Source : {csv_path}")
    console.print(f"  Output : {out_path}\n")

    df = load_and_clean(
        csv_path,
        drop_no_issuedate=not keep_pending,
        verbose=True,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out_path, index=False, engine="pyarrow")
    console.print(f"\n[green]OK[/green] Saved {len(df):,} rows -> {out_path}")


# features


@app.command(help="Build features.parquet and contractor scores.")
def features(
    src: Path = typer.Option(
        None, "--in", help="Path to clean.parquet. Defaults to models/clean.parquet"
    ),
    out: Path = typer.Option(
        None, "--out", help="Output features.parquet. Defaults to models/features.parquet"
    ),
) -> None:
    import pandas as pd

    from civicflow.config import MODELS_DIR, CLEAN_PARQUET, FEATURES_PARQUET, TRAIN_CUTOFF_YEAR
    from civicflow.contractor import build_credit_scores, extract_contractor_info
    from civicflow.features import build_features

    src_path = src or CLEAN_PARQUET
    out_path = out or FEATURES_PARQUET

    if not src_path.exists():
        console.print(f"[red]Error:[/red] {src_path} not found. Run `civicflow clean` first.")
        raise typer.Exit(1)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    console.print("[bold cyan]CivicFlow: features[/bold cyan]")
    console.print(f"  Source : {src_path}")
    console.print(f"  Output : {out_path}\n")

    console.print("  Loading clean data ...")
    df = pd.read_parquet(src_path)
    console.print(f"  {len(df):,} rows")

    console.print("  Parsing contractor strings ...")
    df = extract_contractor_info(df)

    # Shared training-row mask for scoring and feature preprocessing
    # Nullable filed_year means pd.NA rows must be filled out
    train_mask = (df["filed_year"] <= TRAIN_CUTOFF_YEAR).fillna(False)

    console.print("  Computing contractor credit scores (leakage-safe expanding window) ...")
    df = build_credit_scores(df, fit_mask=train_mask)
    contractor_score_stats = df["contractor_score"].describe()
    console.print(f"  Score: mean: {contractor_score_stats['mean']:.1f}  "
                  f"min: {contractor_score_stats['min']:.1f}  "
                  f"max: {contractor_score_stats['max']:.1f}")

    console.print("  Building feature matrix ...")
    import joblib
    from civicflow.config import ENCODER_FILE

    # Fit encoder and numeric medians on training-year rows only to avoid
    # preprocessing leakage from future category levels and distributions
    X, y_class, y_reg, encoders = build_features(df, fit_mask=train_mask)

    # Save feature names so predict/train can stay perfectly aligned
    encoders["feature_names"] = list(X.columns)

    # Attach only the true training targets + identifiers to feat_df
    # (filed_year, contractor_score, etc. are already columns inside X)
    meta_target_cols = ["wait_days", "wait_days_raw", "is_fast_track",
                        "buildingpermitno", "createddate"]
    meta = df[[c for c in meta_target_cols if c in df.columns]].copy()
    feat_df = X.copy()
    for col in meta.columns:
        feat_df[col] = meta[col].values

    out_path.parent.mkdir(parents=True, exist_ok=True)
    feat_df.to_parquet(out_path, index=False, engine="pyarrow")
    joblib.dump(encoders, ENCODER_FILE)
    console.print(f"  Feature matrix: {X.shape[1]} features x {len(X):,} rows")
    console.print(f"\n[green]OK[/green] Saved features -> {out_path}")
    console.print(f"[green]OK[/green] Saved encoders -> {ENCODER_FILE}")


