import pathlib, re
ROOT = pathlib.Path(__file__).resolve().parent.parent
def _unq(s): return s.encode().decode("unicode_escape").encode("latin-1").decode("utf-8")
def load():
    tr = {}
    for f in ROOT.glob("custom_addons/*/i18n/id.po"):
        cur, key, buf = None, None, {"msgid": "", "msgstr": ""}
        for line in f.read_text(encoding="utf-8").splitlines() + [""]:
            m = re.match(r'^(msgid|msgstr) "(.*)"$', line)
            if m:
                key = m.group(1); buf[key] = _unq(m.group(2)); continue
            m = re.match(r'^"(.*)"$', line)
            if m and key: buf[key] += _unq(m.group(1)); continue
            if not line.strip() and buf["msgid"]:
                tr[buf["msgid"]] = buf["msgstr"]; buf = {"msgid": "", "msgstr": ""}; key = None
    return tr
TR = load()
def T(msgid):
    if msgid not in TR or not TR[msgid]:
        raise KeyError("tidak ada terjemahan: " + msgid)
    return TR[msgid]
