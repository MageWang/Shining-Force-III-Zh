"""Local readable-string discovery and preservation decisions, never auto-patching."""
import hashlib
import re

ASCII = re.compile(rb'[\x20-\x7e]{4,}')
UTF16_BE = re.compile(rb'(?:\x00[\x20-\x7e]){4,}')
UTF16_LE = re.compile(rb'(?:[\x20-\x7e]\x00){4,}')
EXTENSION = re.compile(r'\.(?:BIN|SPR|DAT|MPD|CHR|CHP|CPK|SEQ|TON|FNT|ENV|TXT)(?:;1)?$', re.I)
DIAGNOSTIC = re.compile(r'error|failed|failure|not found|illegal|exception|assert|sector|cdrom|memory|address|buffer|overflow|underflow|not allocated|cant get obj|out of cg area|texture area over', re.I)


def readable_spans(data):
    for encoding, pattern in (('ascii', ASCII), ('utf-16-be', UTF16_BE), ('utf-16-le', UTF16_LE)):
        unit = 1 if encoding == 'ascii' else 2
        for match in pattern.finditer(data):
            start, end = match.span()
            if unit == 2 and start % 2:
                continue
            text = match.group().decode(encoding)
            if len(re.findall(r'[A-Za-z]', text)) < 3 or not re.search(r'[A-Za-z]{3}', text):
                continue
            before = start == 0 or data[max(0, start - unit):start] == b'\0' * unit
            after = end == len(data) or data[end:end + unit] == b'\0' * unit
            yield dict(offset=start, byte_length=end - start, encoding=encoding,
                       key=hashlib.sha256(match.group()).hexdigest()[:16],
                       nul_delimited=before and after, text=text)


def classify_span(name, finding):
    text = finding['text'].strip()
    if name.endswith('.TXT'):
        return 'disc_metadata', 'keep_metadata'
    if name == 'X1ENDING.BIN' and finding['encoding'] == 'ascii' and 0x74 <= finding['offset'] <= 0xca8:
        if finding['offset'] not in (0xc0, 0xc70, 0xc8c) and (finding['text'].startswith('  ') or re.search(r'SEGA|SONIC|CAMELOT', text)):
            return 'ending_credit_attribution', 'retain_attribution'
        # User decision: credit roles/headings remain in their original language.
        return 'ending_credit_heading', 'retain_by_user_request'
    if EXTENSION.search(text) and not re.search(r'\s', text):
        return 'resource_reference', 'keep_reference'
    if DIAGNOSTIC.search(text):
        return 'system_or_debug_candidate', 'review_display_path'
    if re.search(r'copyright|sega|camelot|sonic|shining force', text, re.I):
        return 'brand_or_credit_candidate', 'review_context'
    if name.endswith('.DAT') or name.startswith(('X2', 'X8')):
        return 'asset_byte_pattern_candidate', 'unreviewed'
    if re.search(r'_[A-Za-z]|\[[^\]]*\]|TexNo|LOOP :|CAN NOT 2', text):
        return 'program_identifier_candidate', 'keep_identifier'
    words = re.findall(r'[A-Za-z]{3,}', text)
    if finding['nul_delimited'] and len(words) >= 2 and len(text) < 256:
        return 'readable_phrase_candidate', 'review_context'
    return 'unresolved_binary_candidate', 'unreviewed'


def preservation_decision(row, original):
    bank, page_hex, line_hex = row['location'].split(':')
    page, line = int(page_hex, 16), int(line_hex, 16)
    if bank == 'X5DREAM.BIN' and page == 6 and re.fullmatch(r'<00>[A-Z0-9_ ]+<00>', original):
        return 'scene_debug_code', 'retain', '場景／除錯選單代碼；不作為一般地名改寫。'
    if bank == 'X5DREAM.BIN' and page == 1 and 0x37 <= line <= 0x4e:
        return 'editable_name_storage', 'retain', '建置程式明確略過玩家名稱儲存列，維持 ASCII；中文顯示與輸入須另研究。'
    if bank == 'X5DREAM.BIN' and page == 1 and re.fullmatch(r'<00>PC\d+<00>', original):
        return 'unused_pc_placeholder', 'retain', '預留角色槽名稱，維持識別用途；未確認玩家可見時不改寫。'
    if bank == 'X5DREAM.BIN' and page == 0 and line in (0x74, 0x75):
        return 'standard_stat_abbreviation', 'retain', '通用能力縮寫及後接數值控制碼，暫維持既有 UI 寬度。'
    if bank == 'X5DREAM.BIN' and page == 0 and line in (0x80, 0x81, 0x82, 0x83, 0x84, 0x85, 0x86, 0x89):
        return 'stat_heading_candidate', 'retain', '使用者接受沿用既有能力欄位縮寫，保留原文與控制序列，不再列為翻譯待辦。'
    if bank == 'X5SARA1I.BIN' and page == 8 and line == 0x44 and original == '<00>G<00>':
        return 'currency_symbol', 'retain', '金錢符號，維持遊戲既有表示。'
    if re.fullmatch(r'(?:<[0-9A-F]{2}>|[ .?])+', original):
        return 'punctuation_and_controls', 'retain', '停頓／驚訝標點及控制序列；不需要字面翻譯。'
    return 'unclassified', 'needs_review', '尚未辨識，禁止自動替換。'
