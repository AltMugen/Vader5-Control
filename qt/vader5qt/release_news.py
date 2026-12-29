"""Bounded, local-only release news for two public GitHub repositories.

News is descriptive metadata, never an update/firmware capability decision.
No assets, arbitrary URLs, authentication, telemetry, or hardware operations.
"""
from dataclasses import dataclass, field
from datetime import datetime
import json
from functools import lru_cache
import math
import os
from pathlib import Path
import re
import tempfile
import time
import urllib.request

from .app_updates import MAX_RESPONSE, NoRedirect

REPOS = {'app': 'AltMugen/Vader5-Control', 'firmware': 'AltMugen/flydigi-vader-5-pro-fw'}
INTERNAL_CHANNEL_TAG = 'steam-sdl-channel'
MAX_ITEMS = 10
MAX_BODY = 16000
MAX_CACHE = 2 * 1024 * 1024
MAX_SEEN = 200
FRESH_SECONDS = 6 * 60 * 60
TAG = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,100}\Z')
DATE = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z')
LANG_HEADING = re.compile(r'^\s*#{1,3}\s+(?:(English|EN|Русский|Russian|RU)|.*\((EN|RU)\))\s*$', re.I)


def fetch_releases(source):
    url = 'https://api.github.com/repos/' + REPOS[source] + f'/releases?per_page={MAX_ITEMS}'
    req = urllib.request.Request(url, headers={
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'Vader5-Control-Update-Check',
        'X-GitHub-Api-Version': '2022-11-28',
    })
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=5) as response:
        if response.geturl() != url:
            raise ValueError('unexpected release endpoint')
        raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError('release response too large')
    return raw


def _text(value, limit):
    if not isinstance(value, str):
        return ''
    # Plain text only; drop controls/bidi overrides, which could spoof labels.
    return ''.join(ch for ch in value[:limit] if ch in '\n\t' or ch.isprintable()).strip()


def _date(value):
    if not isinstance(value, str) or not DATE.fullmatch(value):
        return False
    try:
        datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')
        return True
    except ValueError:
        return False


def _id(value):
    return type(value) is int and 0 < value < 2**63


@dataclass(frozen=True)
class Entry:
    source: str
    id: int
    tag: str
    title: str
    published: str
    body: str
    preview: bool
    truncated: bool = False

    @property
    def key(self):
        return f'{self.source}:{self.id}'

    @property
    def url(self):
        return 'https://github.com/' + REPOS[self.source] + '/releases/tag/' + self.tag

    def record(self):
        return {'id': self.id, 'tag_name': self.tag, 'name': self.title,
                'published_at': self.published, 'body': self.body, 'draft': False,
                'prerelease': self.preview, 'truncated': self.truncated}


def _entry(source, value, *, cached=False):
    if not isinstance(value, dict) or value.get('draft') is not False or type(value.get('prerelease')) is not bool:
        raise ValueError('invalid release')
    tag, release_id, published = value.get('tag_name'), value.get('id'), value.get('published_at')
    if not isinstance(tag, str) or not TAG.fullmatch(tag) or not _id(release_id) or not _date(published):
        raise ValueError('invalid release identity')
    body = value.get('body')
    if body is None:
        body = ''
    if not isinstance(body, str):
        raise ValueError('invalid release body')
    return Entry(source, release_id, tag, _text(value.get('name'), 200) or tag,
                 published, _text(body, MAX_BODY), value['prerelease'],
                 len(body) > MAX_BODY or (cached and value.get('truncated') is True))


def parse_releases(source, raw):
    if source not in REPOS or len(raw) > MAX_RESPONSE:
        raise ValueError('invalid release source/size')
    values = json.loads(raw)
    if not isinstance(values, list):
        raise ValueError('invalid release response')
    results = {}
    malformed = False
    for value in values[:MAX_ITEMS]:
        if isinstance(value, dict) and (value.get('draft') is True or
                (source == 'app' and value.get('tag_name') == INTERNAL_CHANNEL_TAG)):
            continue
        try:
            item = _entry(source, value)
        except ValueError:
            malformed = True
            continue
        if item.id in results and results[item.id] != item:
            raise ValueError('conflicting duplicate release')
        results[item.id] = item
    if malformed or len({e.tag for e in results.values()}) != len(results):
        raise ValueError('malformed or conflicting release records')
    return tuple(sorted(results.values(), key=lambda e: (e.published, e.id), reverse=True))


def _dominant(text):
    cyr = sum('\u0400' <= ch <= '\u052f' for ch in text)
    latin = sum(ch.isascii() and ch.isalpha() for ch in text)
    total = cyr + latin
    if not total:
        return 'original'
    if cyr / total >= .60:
        return 'ru'
    if cyr / total <= .08:
        return 'en'
    return 'original'


def _readable(text):
    """Display compact plain text, never an active HTML/Markdown document.

    GitHub hard-wrapped paragraph lines are joined; bullets and code blocks
    retain boundaries. Inline URL labels stay readable; the full authored
    note (including original links) remains on the fixed GitHub release page.
    """
    lines = []
    code = False
    previous_heading = False
    for original in text.splitlines():
        if re.fullmatch(r'\s*<a id="(?:english|russian|ru|en)"></a>\s*', original, re.I):
            continue
        if re.fullmatch(r'\s*\[English\]\(#english\)\s*\|\s*\[Русский\]\(#russian\)\s*', original, re.I):
            continue
        if original.strip().startswith('```'):
            code = not code
            lines.append(original)
            previous_heading = True
            continue
        if code:
            lines.append(original)
            continue
        heading = bool(re.match(r'^\s*#{1,6}\s+', original))
        bullet = bool(re.match(r'^\s*(?:[-*+] |\d+\. )', original))
        line = re.sub(r'^\s*#{1,6}\s+', '', original).replace('**', '')
        # Images are never rendered or retrieved; discard their syntax and
        # render ordinary Markdown links as labels only, including anchors.
        line = re.sub(r'!\[[^\]\n]{0,256}\]\([^\)\n]{1,2048}\)', '', line)
        line = re.sub(r'<img\b[^>\n]{0,2048}>', '', line, flags=re.I)
        line = re.sub(r'\[([^\]\n]{0,256})\]\([^\)\n]{1,2048}\)', r'\1', line)
        line = re.sub(r'^\s*[-*+]\s+', '• ', line).strip()
        if not line or heading or bullet or previous_heading or not lines or not lines[-1]:
            lines.append(line)
        elif re.fullmatch(r'-{3,}', line):
            lines.append('')
        else:
            lines[-1] += ' ' + line
        previous_heading = heading or original.endswith('  ')
    return '\n'.join(lines).strip()


@lru_cache(maxsize=80)
def localized_body(body, language):
    """Split only clearly marked bilingual sections; otherwise show original."""
    lines = body.splitlines()
    markers = []
    for i, line in enumerate(lines):
        match = LANG_HEADING.fullmatch(line)
        if match:
            marker = (match.group(1) or match.group(2)).lower()
            markers.append((i, 'ru' if marker in ('ru', 'russian', 'русский') else 'en'))
    parts = {}
    if len(markers) == 2 and markers[0][1] != markers[1][1]:
        for n, (index, lang) in enumerate(markers):
            end = markers[n + 1][0] if n + 1 < len(markers) else len(lines)
            parts[lang] = '\n'.join(lines[index+1:end]).strip()
    elif len(markers) == 1:
        index, lang = markers[0]
        if index > 2:
            parts[lang] = '\n'.join(lines[index+1:]).strip()
            parts['en' if lang == 'ru' else 'ru'] = '\n'.join(lines[:index]).strip()
    if (set(parts) == {'ru', 'en'} and all(_dominant(parts[lang]) == lang for lang in parts)):
        # Do not silently drop unmarked prose before explicitly labelled sections.
        prefix = '\n'.join(lines[:markers[0][0]]) if len(markers) == 2 else ''
        prefix_lines = [line for line in prefix.splitlines() if line.strip() and
                        not re.match(r'^\s*#|^\s*---|^\s*<a id=|^\s*\[English\]', line)]
        if not prefix_lines:
            return _readable(parts[language]), language
    return _readable(body), _dominant(body)


@dataclass
class SourceState:
    entries: tuple = ()
    seen: set = field(default_factory=set)
    unread: set = field(default_factory=set)
    watermark: str = ''
    initialized: bool = False
    fetched: float = 0.0

    def merge(self, entries, now):
        current = {entry.id for entry in entries}
        # First discovery of each repo is history, not a notification backlog.
        # IDs stay read when text is edited or release order changes; old
        # dates never become unread again after the bounded seen list rolls.
        if self.initialized:
            self.unread.update(entry.id for entry in entries
                               if entry.id not in self.seen and
                               (not self.watermark or entry.published >= self.watermark))
        self.unread.intersection_update(current)
        self.seen.update(current)
        # GitHub numeric release IDs are stable; retain current and newest ids.
        self.seen = current | set(sorted(self.seen - current, reverse=True)[:MAX_SEEN-len(current)])
        self.watermark = max([self.watermark] + [e.published for e in entries])
        self.entries = entries
        self.initialized = True
        self.fetched = now

    def fresh(self, now):
        return self.initialized and 0 <= now-self.fetched < FRESH_SECONDS

    def record(self):
        return {'entries': [e.record() for e in self.entries], 'seen': sorted(self.seen),
                'unread': sorted(self.unread), 'watermark': self.watermark,
                'initialized': self.initialized, 'fetched': self.fetched}

    @classmethod
    def restore(cls, source, value):
        if not isinstance(value, dict) or value.get('initialized') is not True:
            return cls()
        entries = value.get('entries')
        seen, unread = value.get('seen'), value.get('unread')
        watermark, fetched = value.get('watermark'), value.get('fetched')
        if (not isinstance(entries, list) or len(entries)>MAX_ITEMS or
                not isinstance(seen, list) or len(seen)>MAX_SEEN or not all(_id(i) for i in seen) or
                not isinstance(unread, list) or len(unread)>MAX_ITEMS or not all(_id(i) for i in unread) or
                not isinstance(watermark, str) or (watermark and not _date(watermark)) or
                type(fetched) not in (int,float) or not math.isfinite(fetched) or not 0 < fetched < 4102444800):
            raise ValueError('invalid news cache')
        parsed = tuple(_entry(source, e, cached=True) for e in entries)
        ids = {e.id for e in parsed}
        if len(ids)!=len(parsed) or not ids.issubset(seen) or not set(unread).issubset(ids):
            raise ValueError('invalid news cache ids')
        if parsed and watermark < max(e.published for e in parsed):
            raise ValueError('invalid news cache watermark')
        # A prior app could have cached the internal channel before this
        # filter was added. It must not surface even before the next refresh.
        if source == 'app':
            hidden = {e.id for e in parsed if e.tag == INTERNAL_CHANNEL_TAG}
            if hidden:
                hidden_dates = {e.published for e in parsed if e.id in hidden}
                parsed = tuple(e for e in parsed if e.id not in hidden)
                seen = set(seen) - hidden
                unread = set(unread) - hidden
                if watermark in hidden_dates:
                    watermark = max((e.published for e in parsed), default='')
        return cls(parsed, set(seen), set(unread), watermark, True, float(fetched))


def load_cache(path):
    states = {source: SourceState() for source in REPOS}
    try:
        with Path(path).open('rb') as stream:
            raw = stream.read(MAX_CACHE+1)
        if len(raw)>MAX_CACHE:
            return states
        cached = json.loads(raw)
        if not isinstance(cached, dict) or cached.get('version') != 1 or not isinstance(cached.get('sources'), dict):
            return states
    except (OSError, ValueError, UnicodeError, RecursionError):
        return states
    for source in states:
        try:
            states[source] = SourceState.restore(source, cached['sources'].get(source))
        except (ValueError, TypeError, OverflowError, RecursionError):
            pass
    return states


def save_cache(path, states):
    path = Path(path)
    payload = json.dumps({'version':1, 'sources': {s: state.record() for s,state in states.items()}}, ensure_ascii=False).encode('utf-8')
    if len(payload)>MAX_CACHE:
        raise ValueError('news cache too large')
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name+'.', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
