"""Generates the deterministic, fully synthetic sales dataset used by the demo and the tests.

Run from the project root:  python sample_data/generate_sales_data.py

The raw file deliberately contains the data-quality problems the agent must handle:
  * 3 exact duplicate rows (orders 1003, 1008, 1012 appear twice)
  * 2 missing quantities (order 1009 is blank, order 1013 is "N/A")
  * inconsistent types: two unit prices are text like "$45.00"
  * inconsistent date formats: ISO dates mixed with "07-Mar-2024"-style dates
"""

from pathlib import Path

HEADER = ["Order ID", "Product", "Quantity", "Unit Price", "Order Date"]

ROWS = [
    ["1001", "Laptop", "2", "1200.00", "2024-01-05"],
    ["1002", "Phone", "3", "650.00", "2024-01-07"],
    ["1003", "Headphones", "5", "80.00", "2024-01-09"],
    ["1004", "Monitor", "2", "300.00", "2024-01-12"],
    ["1005", "Keyboard", "4", "45.00", "2024-01-15"],
    ["1006", "Mouse", "10", "25.00", "2024-01-18"],
    ["1007", "Laptop", "1", "1200.00", "2024-02-02"],
    ["1008", "Phone", "2", "650.00", "2024-02-05"],
    ["1009", "Headphones", "", "80.00", "2024-02-08"],
    ["1010", "Monitor", "3", "300.00", "2024-02-11"],
    ["1003", "Headphones", "5", "80.00", "2024-01-09"],  # duplicate
    ["1011", "Keyboard", "6", "$45.00", "2024-02-14"],
    ["1012", "Mouse", "8", "25.00", "2024-02-17"],
    ["1013", "Laptop", "N/A", "1200.00", "07-Mar-2024"],
    ["1014", "Phone", "1", "$650.00", "2024-03-10"],
    ["1008", "Phone", "2", "650.00", "2024-02-05"],  # duplicate
    ["1015", "Headphones", "7", "80.00", "2024-03-13"],
    ["1016", "Monitor", "1", "300.00", "15-Mar-2024"],
    ["1017", "Mouse", "12", "25.00", "2024-03-20"],
    ["1012", "Mouse", "8", "25.00", "2024-02-17"],  # duplicate
]


def build_csv_text() -> str:
    lines = [",".join(HEADER)] + [",".join(row) for row in ROWS]
    return "\n".join(lines) + "\n"


def main() -> None:
    target = Path(__file__).with_name("sales_raw.csv")
    target.write_text(build_csv_text(), encoding="utf-8", newline="\n")
    print(f"Wrote {target} ({len(ROWS)} rows)")


if __name__ == "__main__":
    main()
