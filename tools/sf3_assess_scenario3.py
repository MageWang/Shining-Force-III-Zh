#!/usr/bin/env python3
"""Assess Scenario 3 translation-data coverage (private source context stays in build/)."""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sf3patch.codec import read_words
from sf3patch.controls import canonical
from sf3patch.disc import Disc

EXPECTED_SHA = '5f843eedc1ff5b680c0a3437a75091db3d6f2216075aa94a910b71ba46701b5a'
SOURCE_REL = Path('SS/SF3/sf3/Shining Force III - Scenario 3 - Bulzome Rising (English v24) (Track 1).bin')
TOKEN = re.compile(r'<[0-9A-F]{2}>')

def key_for(words):
    if any(w > 255 for w in words):
        return None
    return hashlib.sha256(b'\0' + bytes(words)).hexdigest()[:16]

def canonical_text(words):
    # Convert each raw byte control, including atomic control arguments, to <HH>
    # before stripping tokens. Never use a key, location, or page in this value.
    if any(w > 255 for w in words):
        return None
    return TOKEN.sub('', canonical(b'\0' + bytes(words)))

assert canonical_text([ord('A'), ord('B'), 0]) == 'AB'
assert canonical_text([0x11, ord('A'), 0]) == ''

def assess(source, out):
    source = source.resolve(); out = out.resolve()
    if hashlib.sha256(source.read_bytes()).hexdigest() != EXPECTED_SHA:
        raise ValueError('Unsupported source Track 1 SHA-256')
    if not out.is_relative_to(ROOT / 'build' / 'scenario3-assessment'):
        raise ValueError('Private report must remain under build/scenario3-assessment/')
    if out.exists(): raise ValueError('Output directory already exists')
    disc = Disc(source)
    try:
        all_rows=[]; bank_rows=defaultdict(list)
        for rec in disc.files:
            name=rec['name']
            if name.startswith('X5') and name.endswith('.BIN'):
                for row in read_words(disc.read(rec['lba'], rec['size'])):
                    item={'bank':name,'page':row['page'],'line':row['line'],'location':f"{name}:{row['id']}",'words':row['words']}
                    all_rows.append(item); bank_rows[name].append(item)
    finally: disc.fp.close()
    keys=defaultdict(list); full=defaultdict(list); textonly=defaultdict(list); eligible=0; controls=0; candidates=[]
    language_keys=set(); language_text=set()
    for r in all_rows:
        k=key_for(r['words'])
        if k is not None: keys[k].append(r)
        raw=bytes(r['words']) if k is not None else b''.join(w.to_bytes(2,'big') for w in r['words'])
        full[raw].append(r)
        clean=canonical_text(r['words'])
        if clean is None:
            controls += 1
            continue
        textonly[clean].append(r)
        if any(ch.isalpha() for ch in clean):
            eligible+=1; language_text.add(clean)
            if k is not None: language_keys.add(k)
        else: controls+=1
        if clean and not any(ch.isalpha() for ch in clean): candidates.append(r)
    translations=[]
    for p in sorted((ROOT/'translations/scenario3').glob('*.json')):
        data=json.loads(p.read_text(encoding='utf-8-sig'))
        if isinstance(data,dict): data=data.get('translations',[])
        translations.extend((p.name,x) for x in data if isinstance(x,dict) and x.get('key'))
    tkeys={x['key'] for _,x in translations}; known=tkeys & keys.keys()
    locations={loc for k in known for loc in [r['location'] for r in keys[k]]}
    key_bank_counts=Counter(len({r['bank'] for r in v}) for v in keys.values())
    text_bank_counts=Counter(len({r['bank'] for r in v}) for v in textonly.values())
    frequency=key_bank_counts
    raw_frequency=text_bank_counts
    canonical_rows=[r for r in all_rows if canonical_text(r['words']) is not None]
    nonlanguage_keys={key_for(r['words']) for r in canonical_rows if key_for(r['words']) is not None and not any(ch.isalpha() for ch in canonical_text(r['words']))}
    candidate_keys={key_for(r['words']) for r in candidates if key_for(r['words']) is not None}
    empty_positions=sum(not canonical_text(r['words']) for r in canonical_rows)
    empty_keys={key_for(r['words']) for r in canonical_rows if key_for(r['words']) is not None and not canonical_text(r['words'])}
    assert sum(frequency[n] for n in range(1,76)) == len(keys), 'Raw key bank-frequency groups do not sum to unique keys'
    assert sum(raw_frequency[n] for n in range(1,76)) == len(textonly), 'Canonical text bank-frequency groups do not sum to unique text'
    assert eligible + controls == len(all_rows), 'Language/nonlanguage position groups do not sum to records'
    assert len(language_keys) + len(nonlanguage_keys) == len(keys), 'Language/nonlanguage key groups do not sum to unique keys'
    bank_page=defaultdict(Counter)
    for k in known:
        for r in keys[k]: bank_page[r['bank']][str(r['page'])]+=1
    seed=json.loads((ROOT/'data/scenario3-ui-seed.json').read_text(encoding='utf-8-sig'))
    summary={
      'schema_version':1,'status':'source-data assessment only; see separate prototype validation for runtime evidence',
      'source_sha256':EXPECTED_SHA,'x5_bank_count':len(bank_rows),'record_count':len(all_rows),
      'raw_key':{'unique':len(keys),'records_with_byte_keys':sum(map(len,keys.values())),'unkeyable_words_over_255_records':sum(1 for r in all_rows if key_for(r['words']) is None)},
      'english_text':{'unique_full_raw_including_control_differences':len(full),'unique_after_control_token_removal':len(textonly),'unique_texts_containing_letters':len(language_text),'unique_keys_containing_letters':len(language_keys),'positions_with_letter_text':eligible,'positions_without_letter_text':controls,'unique_keys_with_letter_text':len(language_keys),'unique_keys_without_letter_text':len(nonlanguage_keys),'empty_text_positions':empty_positions,'empty_text_unique_keys':len(empty_keys),'nonempty_symbol_control_candidate_positions_not_excluded':len(candidates),'nonempty_symbol_control_candidate_unique_keys_not_excluded':len(candidate_keys),'uncanonicalizable_positions':sum(canonical_text(r['words']) is None for r in all_rows)},
      'raw_key_bank_frequency':{'one_bank':frequency[1],'multiple_but_not_all_75':sum(frequency[f] for f in range(2,75)),'all_75_banks':frequency[75]},
      'raw_text_bank_frequency':{'one_bank':raw_frequency[1],'multiple_but_not_all_75':sum(raw_frequency[f] for f in range(2,75)),'all_75_banks':raw_frequency[75]},
      'translations':{'files':len(list((ROOT/'translations/scenario3').glob('*.json'))),'unique_translation_keys':len(tkeys),'keys_matching_source_strings':len(known),'keys_not_in_source':len(tkeys-known),'matched_source_positions':len(locations),'seed_data_keys':seed['counts']['matched_unique_keys'],'seed_data_positions':seed['counts']['matched_locations'],'coverage_kind':'source key matches only; installed coverage is measured separately'},
      'known_page_counts':{'page_0_7_records':sum(r['page']<8 for r in all_rows),'page_8_plus_records':sum(r['page']>=8 for r in all_rows),'interpretation':'Structural only; pages >=8 are not assumed to be story.'},
      'runtime':{'status':'not evaluated by this tool','evidence':'data/scenario3-prototype-validation.json'},
      'classification':{'story_total':'unknown pending bank/page mapping','player_names':'unclassified; not counted as untranslated backlog','code_and_proper_noun_candidates':'retained for review; not arbitrarily excluded'}
    }
    out.mkdir(parents=True)
    (out/'details.json').write_text(json.dumps({'source_sha256':EXPECTED_SHA,'rows':all_rows,'raw_nonlanguage_candidates':candidates,'matched_keys_by_bank_page':{b:dict(c) for b,c in bank_page.items()}},ensure_ascii=False),encoding='utf-8')
    return summary, frequency, raw_frequency

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--source',type=Path,required=True); ap.add_argument('--out',type=Path,required=True); a=ap.parse_args()
    try:
        s,_,_=assess(a.source,a.out); print(json.dumps(s,ensure_ascii=False,separators=(',',':'))); return 0
    except (ValueError,OSError,KeyError,IndexError) as e: print(f'Error: {e}',file=sys.stderr); return 1
if __name__=='__main__': raise SystemExit(main())
