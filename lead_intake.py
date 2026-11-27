"""Validate and deduplicate lead CSV exports for CRM import."""

import argparse
import csv
import re
from pathlib import Path

FIELDS = ('name', 'email', 'company', 'source')
EMAIL = re.compile(r'[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+')


def normalize(source, accepted, rejected):
    with source.open(encoding='utf-8-sig', newline='') as input_file:
        reader = csv.DictReader(input_file)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError('CSV must contain name, email, company, and source headers')

        rows = []
        errors = []
        seen = set()
        for row in reader:
            item = {field: (row.get(field) or '').strip() for field in FIELDS}
            item['email'] = item['email'].lower()
            if not item['name'] or not EMAIL.fullmatch(item['email']):
                reason = 'Missing name or invalid email'
            elif item['email'] in seen:
                reason = 'Duplicate email'
            else:
                seen.add(item['email'])
                rows.append(item)
                continue
            errors.append({'line': reader.line_num, 'reason': reason})

    for path, columns, records in (
        (accepted, FIELDS, rows),
        (rejected, ('line', 'reason'), errors),
    ):
        with path.open('x', encoding='utf-8', newline='') as output_file:
            writer = csv.DictWriter(output_file, fieldnames=columns)
            writer.writeheader()
            writer.writerows(records)
    return len(rows), len(errors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('accepted', type=Path)
    parser.add_argument('rejected', type=Path)
    args = parser.parse_args()
    try:
        if args.accepted.resolve() == args.rejected.resolve():
            parser.error('choose separate output paths')
        if args.accepted.exists() or args.rejected.exists():
            parser.error('output paths must be new')
        accepted, rejected = normalize(args.source, args.accepted, args.rejected)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f'{error}\n')
    print(f'Accepted {accepted}, rejected {rejected}')
