"""Repair existing OPRB CSV exports offline without opening the checkpoints."""

import argparse
import filecmp
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from benchmark import METRICS, grouped_summary, occlusion_metadata


def refresh(run):
    source = run / "per_image_results.csv"
    # Keep every original CSV field as text, including empty predictions and literal 'NA'.
    rows = pd.read_csv(source, dtype=str, keep_default_na=False)
    density = rows["sample_id"].map(lambda sample: occlusion_metadata(sample)["occlusion_density"])
    changed = int((rows["occlusion_density"] != density).sum())
    rows["occlusion_density"] = density
    valid = rows.loc[rows["status"] == "ok", ["category", "occlusion_density", *METRICS]].copy()
    valid = valid.astype(dict.fromkeys(METRICS, float))
    summary = grouped_summary(valid, ["category", "occlusion_density"])

    # Stage each replacement on the same volume. Rebuilding the summary even when the
    # rows are correct lets a rerun recover if interrupted between the two replacements.
    with TemporaryDirectory(dir=run) as temporary:
        staging = Path(temporary)
        if changed:
            rows.to_csv(staging / source.name, index=False)
        summary_name = "summary_by_occlusion_density.csv"
        summary.to_csv(staging / summary_name)
        for pending in staging.iterdir():
            target = run / pending.name
            if not target.exists() or not filecmp.cmp(pending, target, shallow=False):
                pending.replace(target)
    return changed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path, help="Finished run directories with per_image_results.csv")
    for run in parser.parse_args().runs:
        print(f"{run}: corrected density on {refresh(run)} rows")
