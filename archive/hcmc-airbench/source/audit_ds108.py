"""Compare the original and reproduced DS108 files by timestamp."""

import numpy as np
import pandas as pd

from sources import LOG, ROOT, record


def timestamped(path):
    data = pd.read_csv(path)
    time = pd.to_datetime(data.pop("datetime"), format="mixed")
    assert time.is_unique
    return data.set_index(time).sort_index()


def compare(original, reproduction, originally_observed):
    assert original.index.equals(reproduction.index)
    assert original.columns.equals(reproduction.columns)
    exact = original.eq(reproduction) | (original.isna() & reproduction.isna())
    equivalent = pd.DataFrame(
        np.isclose(original, reproduction, atol=1e-8, rtol=0, equal_nan=True),
        index=original.index, columns=original.columns,
    )
    absent = ~original.index.isin(originally_observed)
    fields = {}
    for column in original:
        delta = original[column].sub(reproduction[column]).abs()
        changed = ~equivalent[column]
        fields[column] = dict(
            different=int(changed.sum()), changed_if_raw_hour_absent=int((changed & absent).sum()),
            changed_if_raw_hour_present=int((changed & ~absent).sum()),
            missing_status_changed=int((original[column].isna() ^ reproduction[column].isna()).sum()),
            max_abs_difference=float(delta.max()), mean_abs_difference=float(delta.mean()),
        )
    return dict(rows=len(original), same_timestamp_keys=True, tolerance=1e-8,
                different_rows_exact=int((~exact).any(axis=1).sum()),
                different_rows=int((~equivalent).any(axis=1).sum()),
                rows_absent_in_raw=int(absent.sum()), values=fields)


def main():
    path = ROOT.parent / "ds108-hcmc-air-quality-2022-2026-main" / "data"
    raw_name = "hcmc_final_dataset_2022_2026.csv"
    processed_name = "hcmc_aqi_dataset_after_preprocess_final.csv"
    raw = timestamped(path / "raw" / raw_name)
    processed = timestamped(path / "processed" / processed_name)
    result = dict(raw=compare(raw, timestamped(path / "reproduced" / raw_name), raw.index),
                  processed=compare(processed, timestamped(path / "reproduced" / processed_name), raw.index))
    record(LOG / "ds108-comparison.json", result)
    for label, data in result.items():
        print(label, data["rows"], data["different_rows"])


if __name__ == "__main__":
    main()
