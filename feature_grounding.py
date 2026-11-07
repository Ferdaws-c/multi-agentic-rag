"""High-signal bilingual capability checks, independent of app names or answers.

These guard common product capabilities that a permissive semantic reviewer can
invent across languages. Absence supports only a source-qualified statement of
missing documentation, never a claim that the product cannot do something.
"""
import re
import unicodedata

CONCEPTS = {
    'video calls': r'video[ -]*(?:calls?|calling|chat|conferenc\w*)|(?:مكالم\w*|اتصال\w*|دردش\w*)\s+(?:ب?الفيديو|فيديو|مريي\w*|مريئ\w*)',
    'voice calls': r'(?:voice|audio)[ -]*calls?|مكالم\w*\s+صوتي\w*',
    'offline use': r'\boffline\b|بدون\s+(?:انترنت|اتصال)|دون\s+انترنت',
    'Bluetooth': r'\bbluetooth\b|بلوتوث',
    'unlimited use': r'\bunlimited\b|غير\s+محدود\w*|بلا\s+حدود',
    'end-to-end encryption': r'end[ -]to[ -]end|من\s+طرف\s+الي\s+طرف',
    'money transfers': r'(?:send|transfer)\w*\s+money|تحويل\w*\s+(?:الاموال|اموال)|ارسال\s+(?:الاموال|اموال)',
}


def normalize(text):
    text = unicodedata.normalize('NFKC', text).casefold()
    text = ''.join(c for c in text if unicodedata.category(c) != 'Mn' and c != 'ـ')
    return text.translate(str.maketrans('أإآى', 'اااي'))


def unsupported_features(answer, sources):
    source_text = normalize('\n'.join(s.get('content', '') for s in sources))
    missing = set()
    for sentence in re.split(r'(?<=[.!?؟؛])\s+|\n+', normalize(answer)):
        qualified_absence = (re.search(r'\b(?:sources?|passages?|page|website|site|text|document)\b|الموقع|المصدر|الصفحه|النص|المقاطع|الوثيقه|الملف', sentence)
            and re.search(r'(?:(?:does|do) not|doesn.t|don.t|not)\s+(?:mention|mentioned|document|describe|contain)|no (?:mention|documentation|information)|not (?:mentioned|documented|described|specified|stated|provided)|لا (?:يذكر|تذكر|يوجد|توجد)|لم يذكر|لم يرد|غير مذكور', sentence))
        if re.search(r'\b(?:but|however|and|yet)\b[^.!?]{0,80}\b(?:can|supports?|offers?|allows?|provides?|enables?)\b', sentence):
            qualified_absence = False
        for concept, pattern in CONCEPTS.items():
            if re.search(pattern, sentence) and not re.search(pattern, source_text) and not qualified_absence:
                missing.add(concept)
    return sorted(missing)


def supported_source_absence(answer, requested, sources):
    """Verify a generated, source-qualified absence statement conservatively.

    Feature absence is checked against actual supplied text. A restricted
    statement vocabulary permits only the documentation limitation, not a
    positive/negative product capability or an added explanation.
    """
    if not requested or unsupported_features(answer, sources):
        return False
    text = normalize(answer)
    source_text = normalize('\n'.join(s.get('content', '') for s in sources))
    present = {key for key, pattern in CONCEPTS.items() if re.search(pattern, text)}
    if present != set(requested) or any(re.search(CONCEPTS[key], source_text) for key in requested):
        return False
    if re.search(r'[0-9;!?؟؛]|\b(?:but|however|and|because|therefore|so|yet)\b', text):
        return False
    if not re.search(r'(?:(?:does|do) not|doesn.t|don.t|not)\s+(?:mention|mentioned|document|documented|describe|described|contain|include|specified|state)|no (?:mention|documentation|information)|لا (?:يذكر|تذكر|يوجد|توجد)|لم يذكر|لم يرد|غير مذكور', text):
        return False
    if not re.search(r'\b(?:sources?|passages?|page|website|site|text|document|documentation)\b|الموقع|المصدر|الصفحه|النص|المقاطع|الوثيقه|الملف', text):
        return False
    for key in requested:
        text = re.sub(CONCEPTS[key], ' ', text)
    allowed = set('the a an supplied provided saved available source sources passage passages page website site text document documentation not no do does doesn don t contain include mention mentioned document documented describe described specify specified state stated information details about regarding whether support supported feature features any requested is are was were in on of for to this that it its has have been by explicitly currently doesnot'.split())
    allowed.update('النص المصدر الموقع الصفحه المقاطع المقدمه المقدم الوثيقه الملف لا لم غير مذكور مذكوره يذكر تذكر يوجد توجد يرد في عن اي معلومات حول بشان الخاصيه الميزه المطلوبه يوضح'.split())
    return set(re.findall(r'\w+', text)) <= allowed
