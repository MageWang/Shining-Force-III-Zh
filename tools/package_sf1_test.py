#!/usr/bin/env python3
"""Package a verified local SF1 graphics build as a playable two-track test disc."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from sf3patch import bps
from sf3patch.project import ROOT, manifest, require_source, sha

INSTRUCTIONS = """Shining Force III 第一部 繁體中文測試版

使用方式：在支援 Sega Saturn 的模擬器中載入本資料夾的 .cue。
兩份 .bin 必須與 .cue 放在同一資料夾；不要只載入音軌。
模擬器及合法可用的韌體由使用者自行準備，本測試包不含這些檔案。

內容：第一部 B30-R2 譯文、六章圖片、章末標籤、讀取提示、標題／開始提示與結尾圖片。
片尾 credit 職務、署名與已接受的保留項目維持原文。

測試重點：完整通關、第二至六章轉場、章末與真正結尾、一般存讀檔、文字破框及漏字。
已確認開機至第一章開場；後續章節圖片與結尾做過替代位置顯示測試。
尚未宣告完整通關、一般存讀檔或跨部繼承驗證完成。
請使用獨立存檔進行試玩，記錄問題發生位置與重現步驟。

test-manifest.json 及 checksums.sha256 提供版本與檔案驗證資訊。
本機測試包不提交 Git；公開散布內容以 BPS、工具及必要說明為限。
"""


def package(source, build_dir, destination, prefix):
    source, build_dir, destination = source.resolve(), build_dir.resolve(), destination.resolve()
    if not build_dir.is_relative_to(ROOT / 'build'):
        raise ValueError('Input must be a local build/ directory')
    if not any(destination.is_relative_to(ROOT / name) for name in ('build', 'dist')):
        raise ValueError('Test packages must stay in ignored build/ or dist/')
    if not re.fullmatch(r'SF3-[A-Za-z0-9._-]+', prefix):
        raise ValueError('Expected a simple SF3- prefixed package name')
    release = manifest("B30-R2")
    require_source(source, release)
    report = json.loads((build_dir / 'verification.json').read_text(encoding='utf-8'))
    if not report.get('source_unchanged') or not report.get('audio_included') or report.get('bps_roundtrip') != 'OK':
        raise ValueError('Build is missing source/audio/BPS verification')
    if report['source_sha256'] != release['source_sha256'] or report.get('chapter_preview_in_first_slot') or report.get('end_labels_preview_in_first_slot') or report.get('ending_preview_in_title_slot'):
        raise ValueError('Not a normal Scenario 1 playtest build')
    original_prefix = 'SF3-Scenario1-ZH-Graphics-Test'
    track1, track2 = (build_dir / (original_prefix + suffix) for suffix in ('-Track1.bin', '-Track2.bin'))
    patch = build_dir / (original_prefix + '.bps')
    if sha(track1) != report['target_sha256'] or sha(track2) != release['source_audio_sha256'] or sha(patch) != report['patch_sha256']:
        raise ValueError('Local build hash mismatch')
    applied_hash = hashlib.sha256(bps.apply(source.read_bytes(), patch.read_bytes())).hexdigest()
    if applied_hash != report['target_sha256']:
        raise ValueError('Packaged patch does not reproduce target')
    destination.mkdir(parents=True, exist_ok=False)
    for path, suffix in ((track1, '-Track1.bin'), (track2, '-Track2.bin'), (patch, '.bps')):
        target = destination / (prefix + suffix)
        shutil.copyfile(path, target)
        if sha(target) != sha(path):
            raise ValueError('Packaged file hash mismatch')
    cue_name = prefix + '.cue'
    (destination / cue_name).write_text(
        f'FILE "{prefix}-Track1.bin" BINARY\n  TRACK 01 MODE1/2352\n    INDEX 01 00:00:00\n'
        f'FILE "{prefix}-Track2.bin" BINARY\n  TRACK 02 AUDIO\n    INDEX 00 00:00:00\n    INDEX 01 00:02:00\n', encoding='ascii')
    (destination / 'PLAYTEST.txt').write_text(INSTRUCTIONS, encoding='utf-8')
    packaged = dict(schema_version=1, release=prefix, game=release['game'], base_release=release['release'],
                    status='playtest-not-full-gameplay-verified', source_sha256=release['source_sha256'],
                    target_sha256=report['target_sha256'], audio_sha256=release['source_audio_sha256'],
                    patch_sha256=report['patch_sha256'], cue=cue_name, fully_localized=False,
                    chapter_transition_validation='pending', normal_save_validation='pending',
                    files={p.name: sha(p) for p in sorted(destination.iterdir())})
    (destination / 'test-manifest.json').write_text(json.dumps(packaged, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (destination / 'checksums.sha256').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(destination.iterdir()) if p.is_file()), encoding='ascii')
    require_source(source, release)
    return {'output': str(destination), 'cue': str(destination / cue_name), 'target_sha256': report['target_sha256']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--from-build', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--prefix', default='SF3-Scenario1-ZH-Test')
    args = parser.parse_args()
    try:
        print(json.dumps(package(args.source, args.from_build, args.out, args.prefix), ensure_ascii=False))
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f'Error: {error}\n')


if __name__ == '__main__':
    main()
