"""Copy a directory of papers into a fresh, indexed collection."""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import shutil
from urllib.parse import quote

from pypdf import PdfReader
import requests


def doi_of(path):
    with path.open('rb') as stream:
        reader = PdfReader(stream)
        for page in reader.pages[:2]:
            match = re.search(r'10\.\d{4,9}/[-._;()/:A-Z0-9]+', page.extract_text(), re.I)
            if match:
                doi = match[0].rstrip('.;')
                if doi.endswith(')') and doi.count(')') > doi.count('('):
                    doi = doi[:-1]
                return doi
    return ''


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def metadata(doi):
    response = requests.get('https://api.crossref.org/works/' + quote(doi, safe=''),
                            timeout=10, headers={'User-Agent': 'ChemPaperSort/0.1'})
    response.raise_for_status()
    data = response.json()['message']
    authors = data.get('author') or []
    names = [' '.join(filter(None, (a.get('given'), a.get('family') or a.get('name'))))
             for a in authors]
    dates = (data.get('published') or {}).get('date-parts') or [[]]
    return dict(title=(data.get('title') or [''])[0],
                journal=(data.get('container-title') or [''])[0],
                year=(dates[0] or [''])[0], authors='; '.join(names),
                first=authors[0].get('family') if authors else '')


def clean(value):
    return re.sub(r'[^\w-]+', '_', str(value)).strip('_')


def filename(info, path):
    return '_'.join([clean(info.get('first') or 'Unknown')[:30],
                     clean(info.get('year') or 'nd')[:4],
                     clean(info.get('title') or path.stem)[:65]]) + '.pdf'


def organize(source, target, offline=False):
    if not source.is_dir():
        raise ValueError('Input must be a directory')
    files = sorted(p for p in source.iterdir() if p.is_file() and p.suffix.lower() == '.pdf')
    target.mkdir(parents=True, exist_ok=False)
    seen = {}
    fields = 'filename title authors journal year doi duplicate output status'.split()
    with (target / 'index.csv').open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fields, extrasaction='ignore')
        writer.writeheader()
        for path in files:
            key = digest(path)
            if key not in seen:
                info = dict(doi='', status='DOI missing')
                try:
                    info['doi'] = doi_of(path)
                except Exception as error:
                    info['status'] = 'PDF error ' + type(error).__name__
                if info['doi']:
                    info['status'] = 'offline'
                    if not offline:
                        try:
                            info.update(metadata(info['doi']))
                            info['status'] = 'lookup complete'
                        except (requests.RequestException, ValueError, LookupError, TypeError, AttributeError):
                            info['status'] = 'lookup failed'
                dest = target / filename(info, path)
                base = dest.stem
                number = 1
                while dest.exists():
                    number += 1
                    dest = target / f'{base}_{number}.pdf'
                shutil.copyfile(path, dest)
                seen[key] = dict(info, output=dest.name, filename=path.name)
            row = seen[key]
            record = dict(row, filename=path.name, duplicate='yes' if row['filename'] != path.name else 'no')
            # Avoid spreadsheet formula interpretation of untrusted metadata.
            writer.writerow({k: "'" + v if isinstance(v, str) and v.lstrip().startswith(
                ('=', '+', '-', '@')) else v for k, v in record.items()})
    print(f'{len(files)} PDFs, {len(seen)} unique copies in {target}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path, help='New directory only')
    parser.add_argument('--offline', action='store_true', help='Skip Crossref')
    args = parser.parse_args()
    try:
        organize(args.source, args.target, args.offline)
    except (OSError, ValueError) as error:
        parser.error(str(error))
