#!/usr/bin/env python3
"""Audit non-X5 strings and preserved rows using local English v24 input.

Outputs include original context and must remain in this repository's build/.
public-report.json and preserve-review.json contain only metadata and Chinese notes.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from sf3patch.audit import classify_span, preservation_decision, readable_spans
from sf3patch.controls import canonical
from sf3patch.disc import Disc
from sf3patch.project import ROOT, manifest, require_source, source_records, translation_rows, verify


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def audit(source, out):
    config = manifest()
    verify()
    source, out = source.resolve(), out.resolve()
    if not out.is_relative_to(ROOT / 'build'):
        raise ValueError('Audit context must stay inside ignored build/')
    require_source(source, config)
    out.mkdir(parents=True, exist_ok=False)
    disc = Disc(source)
    findings, summaries, inventory = [], [], []
    known_banks = set(config['banks'])
    actual_banks = {r['name'] for r in disc.files if r['name'].startswith('X5') and r['name'].endswith('.BIN')}
    try:
        for record in disc.files:
            name = record['name']
            inventory.append({'file': name, 'bytes': record['size'], 'lba': record['lba']})
            if name in known_banks or Path(name).suffix not in {'.BIN', '.DAT', '.TXT', '.FNT'}:
                continue
            data = disc.read(record['lba'], record['size'])
            rows = []
            for finding in readable_spans(data):
                category, decision = classify_span(name, finding)
                row = dict(file=name, **finding, category=category, decision=decision)
                findings.append(row)
                rows.append(row)
            summaries.append({'file': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                              'findings': len(rows), 'categories': dict(Counter(r['category'] for r in rows))})
    finally:
        disc.fp.close()
    _, locations, _ = source_records(source, config)
    occurrence_counts = Counter(locations.values())
    preserved, reviewed = [], []
    for row in translation_rows(config):
        if not row.get('preserve'):
            continue
        raw = locations[row['location']]
        if hashlib.sha256(raw).hexdigest()[:16] != row['key']:
            raise ValueError('Preserved row source key mismatch')
        original = canonical(raw)
        category, decision, reason = preservation_decision(row, original)
        review = dict(key=row['key'], location=row['location'], category=category,
                      decision=decision, occurrences=occurrence_counts[raw], reason_zh=reason)
        reviewed.append(review)
        preserved.append({**review, 'source': original})
    public_findings = [{k: v for k, v in r.items() if k != 'text'} for r in findings
                       if r['decision'] not in ('unreviewed', 'keep_reference', 'keep_metadata', 'keep_identifier', 'retain_attribution', 'retain_by_user_request')]
    retained_headings = [{k: v for k, v in r.items() if k != 'text'} for r in findings
                         if r['category'] == 'ending_credit_heading']
    report = dict(schema_version=1, base_release=config['release'], source_sha256=config['source_sha256'],
                  disc_files=len(inventory), scanned_files=len(summaries),
                  scanned_extensions=['.BIN', '.DAT', '.TXT', '.FNT'],
                  encodings=['ascii', 'utf-16-be', 'utf-16-le'],
                  known_x5_banks=len(known_banks),
                  unlisted_x5_banks=sorted(actual_banks - known_banks), missing_x5_banks=sorted(known_banks - actual_banks),
                  findings=len(findings), categories=dict(Counter(r['category'] for r in findings)),
                  scanned_source_files=summaries, attention_candidates=public_findings,
                  retained_credit_headings=retained_headings,
                  preserved_rows=len(reviewed), preserve_categories=dict(Counter(r['category'] for r in reviewed)),
                  preserve_decisions=dict(Counter(r['decision'] for r in reviewed)),
                  complete_localization_audit=False,
                  limitations_zh=['可讀字串掃描不涵蓋任意壓縮、自訂字碼及圖片內文字。',
                                  '命中可能是指令、座標或模型資料；候選分類不是玩家可見的證據。',
                                  '未自動修改任何字串；待追蹤顯示路徑及字型容量後才能決定替換。'])
    write_json(out / 'disc-inventory.json', inventory)
    write_json(out / 'non-x5-context.json', findings)
    write_json(out / 'preserved-context.json', preserved)
    write_json(out / 'preserve-review.json', dict(schema_version=1, base_release=config['release'], entries=reviewed))
    write_json(out / 'public-report.json', report)
    require_source(source, config)
    return {'scanned_files': len(summaries), 'findings': len(findings), 'categories': report['categories'],
            'preserve_categories': report['preserve_categories'], 'preserve_decisions': report['preserve_decisions'],
            'unlisted_x5_banks': report['unlisted_x5_banks'], 'source_unchanged': True, 'output': str(out)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.source, args.out), ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, IndexError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
