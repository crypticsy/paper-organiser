import csv
from datetime import datetime, timezone

import os
from pathlib import Path

from paper_organiser.batch import file_digest
from paper_organiser.naming import CONVENTIONAL_NAME


def rename_approved(directory, results, approved_filenames, apply=False):
    """Preview or apply explicitly approved PDF renames.

    Parameters
    ----------
    directory : str or pathlib.Path
        Folder containing the PDFs.
    results : list of dict
        Results produced by analyse_folder().
    approved_filenames : iterable of str
        Original filenames approved for renaming.
    apply : bool, optional
        False previews the renames. True applies them.

    Returns
    -------
    list of tuple
        Original and proposed filenames.
    """

    directory = Path(directory).resolve()

    if not directory.is_dir():
        raise NotADirectoryError(f"Folder not found: {directory}")

    approved = list(approved_filenames)

    if len(approved) != len(set(approved)):
        raise ValueError("An approved filename was listed more than once")

    by_name = {}

    for item in results:
        name = item["current_filename"]

        if name in by_name:
            raise ValueError(f"Duplicate result: {name}")

        by_name[name] = item

    existing = {
        path.name.casefold()
        for path in directory.iterdir()
    }

    targets = set()
    planned = []

    for original in approved:
        if original not in by_name:
            raise ValueError(f"No result for approved file: {original}")

        item = by_name[original]
        proposed = item.get("proposed_filename", "")

        if (
            not isinstance(original, str)
            or not isinstance(proposed, str)
            or not original
            or not proposed
            or Path(original).name != original
            or Path(proposed).name != proposed
            or "/" in original
            or "\\" in original
            or "/" in proposed
            or "\\" in proposed
        ):
            raise ValueError(f"Invalid filename in result: {original!r}")

        if not original.lower().endswith(".pdf"):
            raise ValueError(f"Source is not a PDF: {original}")

        if not CONVENTIONAL_NAME.fullmatch(proposed):
            raise ValueError(f"Invalid proposed name: {proposed}")

        source = directory / original
        target = directory / proposed

        if source.is_symlink() or not source.is_file():
            raise ValueError(f"Source missing or not a regular file: {original}")

        if not item.get("sha256") or file_digest(source) != item["sha256"]:
            raise ValueError(f"Source changed since analysis: {original}")

        source_read = source.stem.endswith("~")
        target_read = target.stem.endswith("~")

        if source_read != target_read:
            raise ValueError(f"Read marker would change: {original}")

        target_key = proposed.casefold()

        if target_key in existing or target_key in targets:
            raise FileExistsError(f"Destination already exists: {proposed}")

        targets.add(target_key)
        planned.append((source, target))

    # All entries have passed validation before any rename begins.
    if apply:
        log_path = directory / "paper_organiser_rename_log.csv"
        new_log = not log_path.exists()

        # Open the log before changing any files.
        with log_path.open("a", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)

            if new_log:
                writer.writerow(
                    ["timestamp_utc", "original_filename", "new_filename"]
                )
                file.flush()

            for source, target in planned:
                try:
                    # The destination must not already exist.
                    os.link(source, target)

                    try:
                        source.unlink()
                    except OSError as error:
                        raise OSError(
                            f"Created {target.name}, but could not remove "
                            f"{source.name}. Both files may exist."
                        ) from error

                except OSError as error:
                    raise OSError(
                        f"Stopped while renaming {source.name}: {error}. "
                        f"Earlier completed renames are recorded in {log_path}."
                    ) from error

                try:
                    writer.writerow([
                        datetime.now(timezone.utc).isoformat(),
                        source.name,
                        target.name,
                    ])
                    file.flush()

                except OSError as error:
                    raise OSError(
                        f"Renamed {source.name} to {target.name}, but could "
                        f"not update the log: {error}"
                    ) from error

                print(f"Renamed: {source.name} -> {target.name}")

        print(f"Rename log: {log_path}")

    return [(source.name, target.name) for source, target in planned]