"""Conservative OCR content checks; not a document authenticity detector."""
import re
from core import fold

def clean_identifying_marks(value):
    # OCR may truncate or misspell the printed English heading.
    return re.sub(r'^\s*[/ :：.-]*personal\s+identific[a-z]*(?:\s+marks)?\s*[/ :：.-]*', '', str(value), flags=re.I).strip()

def extract_identifying_marks(lines):
    import unicodedata
    label=r'dac diem nhan dang|personal identification(?: marks)?|identification marks'
    stop=r'ngay cap|date of issue|cuc truong|bo cong an|canh sat|ngon tro|van tay|finger|thumb|co gia tri den|date of expiry|noi cu tru|ngay\b|idvnm|^\d'
    for i,raw in enumerate(lines):
        line=unicodedata.normalize('NFC',raw)
        found=re.search(label,fold(line).lower())
        if not found:
            continue
        value=line[found.end():].strip(' :：/.-')
        # Remove the second language label, including when it occupies its own line.
        parts=[value]+[unicodedata.normalize('NFC',v) for v in lines[i+1:i+6]]
        collected=[]
        for part in parts:
            part=part.strip(' :：/.-')
            part=clean_identifying_marks(part)
            part=re.sub(r'^Identification marks\s*[:：/.-]*','',part,flags=re.I).strip()
            if not part:
                continue
            boundary=re.search(stop,fold(part).lower())
            if boundary:
                prefix=part[:boundary.start()].strip(' :：/.-')
                if prefix:
                    collected.append(prefix)
                break
            collected.append(part)
        if collected:
            return ' '.join(collected)
    return ''

def inspect_card_text(rows, side):
    lines=[str(row[0]) for row in rows]
    text=fold(' '.join(lines)).lower()
    text=re.sub(r'[^a-z0-9]+',' ',text)
    def has(*phrases):
        return any(phrase in text for phrase in phrases)
    if side=='front':
        title=has('can cuoc cong dan','citizen identity card','the can cuoc','identity card') or ('can cuoc' in text)
        national=has('cong hoa xa hoi','socialist republic','doc lap tu do')
        labels=sum([has('ho va ten','full name','ho ten'),has('ngay sinh','date of birth'),has('gioi tinh','sex'),has('quoc tich','nationality')])
        valid=title and national and labels>=2
        markers=labels+int(title)+int(national)
    else:
        groups=[has('dac diem nhan dang','personal identification','identification marks'),
                has('ngay cap','date of issue','ngay thang nam'),
                has('cuc truong','bo cong an','ministry of public security','canh sat','quan ly hanh chinh'),
                has('ngon tro','van tay','finger','thumb'),
                has('noi cu tru','noi thuong tru','place of residence','noi dang ky khai sinh','place of birth'),
                has('co gia tri den','date of expiry','ngay het han')]
        markers=sum(groups)
        # Back layouts vary by card generation; require at least two independent label groups.
        valid=markers>=2
    extra={}
    if side=='back':
        extra['Đặc điểm nhận dạng']=extract_identifying_marks(lines) or 'Không có'
    for i,line in enumerate(lines):
        normalized=fold(line).lower()
        for label,pattern in [('Ngày cấp',r'ngay cap|date of issue'),('Ngày hết hạn',r'co gia tri den|date of expiry|ngay het han')]:
            if re.search(pattern,normalized):
                candidate=' '.join(lines[i:i+2])
                date=re.search(r'\b\d{1,2}[/.-]\d{1,2}[/.-]\d{4}\b',candidate)
                if date: extra[label]=date.group()
    # An explicit 12-digit identity number, if legible, can be checked for conflict.
    ids=re.findall(r'(?<!\d)\d{12}(?!\d)',' '.join(lines))
    return {'side':side,'looks_like_card':valid,'marker_count':markers,'extra_fields':extra,
            'identity_numbers':list(dict.fromkeys(ids))}
