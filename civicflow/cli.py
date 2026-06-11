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


