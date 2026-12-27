"""Read-only public release discovery for the *application*, never firmware."""
from dataclasses import dataclass
import json
from pathlib import Path
import re
import urllib.request

API = 'https://api.github.com/repos/AltMugen/Vader5-Control/releases/latest'
RELEASE_PREFIX = 'https://github.com/AltMugen/Vader5-Control/releases/tag/'
MAX_RESPONSE = 1024 * 1024
_VERSION = re.compile(r'v?(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})')


def version_key(text):
    """Only numeric stable versions are comparable; no lexical ordering."""
    match = _VERSION.fullmatch(text) if isinstance(text, str) else None
    return tuple(map(int, match.groups())) if match else None


def current_version(*,display=False):
    try:
        version = (Path(__file__).resolve().parents[1] / 'APP-VERSION').read_text(encoding='ascii').strip()
    except (OSError, UnicodeError):
        return ''
    # Compare a locally stamped integration build against its stable base.
    # Remote release parsing stays strictly numeric.
    key = version_key(re.sub(r'-local\.[0-9]{3}$', '', version))
    if key is None:
        return ''
    return version if display else '.'.join(map(str,key))


@dataclass(frozen=True)
class Release:
    tag: str
    version: str
    url: str


def parse_release(raw):
    """Reject untrusted links and non-stable tags; construct our own URL."""
    if len(raw) > MAX_RESPONSE:
        raise ValueError('release response too large')
    response = json.loads(raw)
    if not isinstance(response, dict):
        raise ValueError('invalid release response')
    if response.get('draft') is not False or response.get('prerelease') is not False:
        return None
    tag = response.get('tag_name')
    parsed = version_key(tag)
    if parsed is None:
        return None
    return Release(tag, '.'.join(map(str, parsed)), RELEASE_PREFIX + tag)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # The repository URL is fixed. Never forward a request to an arbitrary host.
        return None


def fetch_latest():
    req = urllib.request.Request(API, headers={
        'Accept':'application/vnd.github+json',
        'User-Agent':'Vader5-Control-Update-Check',
        'X-GitHub-Api-Version':'2022-11-28',
    })
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(req, timeout=5) as response:
        if response.geturl() != API:
            raise ValueError('unexpected release endpoint')
        raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError('release response too large')
    return raw
