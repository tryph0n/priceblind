#!/usr/bin/env python3
"""Compare a `mysql --batch` catalogue export with the truth dumped from the shop software.

Usage: python3 compare.py export.tsv truth.json
Prints every mismatch. Exit status 1 if there is any.
"""

import argparse
import html
import json
import re
import sys

COLUMNS = ["id", "title", "description", "product_type", "price", "availability", "link", "image_link", "mpn", "gtin"]


def unescape(field):
    """Undo the escaping done by `mysql --batch`."""
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t", "0": "\0"}.get(m.group(1), m.group(1)), field)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export")
    parser.add_argument("truth")
    args = parser.parse_args()

    with open(args.export, encoding="utf-8", newline="") as handle:
        lines = handle.read().split("\n")
    header = lines[0].split("\t")
    errors = [] if header in (COLUMNS, [*COLUMNS, "price_is_from"]) else [f"columns are {header}"]
    rows = {}
    for line in lines[1:]:
        if line:
            row = dict(zip(header, map(unescape, line.split("\t")), strict=False))
            if row["id"] in rows:
                errors.append(f"id {row['id']}: listed twice")
            rows[row["id"]] = row

    with open(args.truth, encoding="utf-8") as handle:
        truth = {str(t["id"]): t for t in json.load(handle)}

    exact = 0
    for key, want in truth.items():
        got = rows.get(key)
        if got is None:
            errors.append(f"id {key}: MISSING ({want['title']})")
            continue
        wrong = []
        if html.unescape(got["title"]) != html.unescape(want["title"]):
            wrong.append(f"title {got['title']!r} != {want['title']!r}")
        # A product filed in several categories: any of them is right.
        categories = want["category"] if isinstance(want["category"], list) else [want["category"]]
        categories = [html.unescape(c) for c in categories if c] or ["NULL"]
        if html.unescape(got["product_type"]) not in categories:
            wrong.append(f"category {got['product_type']!r} not in {categories}")
        price = None if got["price"] == "NULL" else float(got["price"])
        if (price is None) != (want["price"] is None) or (price is not None and abs(price - want["price"]) > 0.005):
            wrong.append(f"price {price} != {want['price']}")
        if "price_is_from" in want and got.get("price_is_from") != want["price_is_from"]:
            wrong.append(f"price_is_from {got.get('price_is_from')!r} != {want['price_is_from']!r}")
        if got["availability"] != want["availability"]:
            wrong.append(f"availability {got['availability']} != {want['availability']}")
        if "reference" in want and got["mpn"] != want["reference"]:
            wrong.append(f"mpn {got['mpn']!r} != {want['reference']!r}")
        if "gtin" in want and got["gtin"] != want["gtin"]:
            wrong.append(f"gtin {got['gtin']!r} != {want['gtin']!r}")
        if "image" in want:
            image = got["image_link"]
            if (image == "") != (want["image"] == "") or not image.endswith(want["image"]):
                wrong.append(f"image {image!r} != {want['image']!r}")
        if not re.search(rf"(id_product|[?&]p)={key}(&|$)", got["link"]):
            wrong.append(f"link {got['link']!r}")
        if wrong:
            errors.append(f"id {key}: " + "; ".join(wrong))
        else:
            exact += 1
    for key in rows.keys() - truth.keys():
        errors.append(f"id {key}: EXTRA ({rows[key]['title']})")

    for error in errors:
        print("  " + error)
    print(f"{args.export}: {len(rows)} rows, {len(truth)} expected, {exact} exact, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
