import argparse
from pathlib import Path

from paper_organiser.batch import analyse_folder
from paper_organiser.reporting import create_review_table


def main():
    parser = argparse.ArgumentParser(
        description="Generate a review report for a folder of academic PDFs."
    )
    parser.add_argument("pdf_directory", type=Path, help="Folder containing the PDFs")
    args = parser.parse_args()

    results = analyse_folder(
        args.pdf_directory,
        max_pages=3,
        timeout=120,
    )

    report = create_review_table(
        results,
        pdf_directory=args.pdf_directory,
        overwrite=True,
    )

    print(f"\nReview table: {report}")
    print("No PDFs were renamed.")


if __name__ == "__main__":
    main()