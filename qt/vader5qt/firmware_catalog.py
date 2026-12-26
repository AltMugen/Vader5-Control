"""Optional, download-only F5 firmware catalog. No hardware or flasher calls."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import quote, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from . import native_flasher as native
from .upstream_images import UPSTREAM_RELEASES, UPSTREAM_PIN, upstream_version as _upstream_version
from .network_retry import _transient_network, RETRY_DELAYS

REPOS = {'fork': 'AltMugen/flydigi-vader-5-pro-fw', 'upstream': 'savely-krasovsky/flydigi-vader-5-pro-fw'}
STOCK_BASE = 'https://api-web.cdn.flydigi.com/devicefirmwares/2026/12/02/'
STOCK_DOC = 'https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw/blob/master/docs/flashing.md'
MAX_IMAGE = 1024 * 1024
MAX_JSON = 1024 * 1024
SHA = re.compile(r'[a-f0-9]{64}\Z')
TAG = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,100}\Z')
FILE = re.compile(r'(F5-(?:Main|RF|Dongle)\.bin|SI-[0-9]\.[0-9]\.[0-9]\.[0-9]\.ufw)\Z')
# Audited release artifacts, not the fork's default branch. Compared with
# upstream master 504e6c50 on 2026-12-25. Feature descriptions are only assigned
# to an exact tag + digest + role match, never a similarly named future asset.
AUDITED_UPSTREAM = '504e6c50eee78ee6baf84338b31bdc5ac3a97fdf'
FORK_PREVIEWS = {
    'altmugen-0.1.0-lighting.1': (1,'d99a60b548e6a6e75d75601ba10bde50ac648b7c',{
        'main':'ab0630bcb102f348538e31e5a4562149731108084ca531af5625c3f287776ae2',
        'rf':'3b7d93d740dd3c7ebcee80eb5ed8fd955fe9431de8ecb2e41facf0973b81cb92',
        'dongle':'d3cb09d9cee032c2aeeec63ba90a62ad9612f4b45eac111030b783e9e1c70182'}),
    'altmugen-0.1.0-lighting.2': (2,'60b7c6ced64d4a1acf90929ab6cebda7876b580b',{
        'main':'21681f954cd008cedd4197c8b073de6a82d6c682920595e0afbb6cbfef5b3bfd',
        'rf':'41b8bcc5e2433391064bfb24c9187e3c6ba44986a49809a4fcbb22b984a3291f',
        'dongle':'5e7031363819d8cc6b4408f672db37ebaba0c7efb764b1426b577fdfafc3ab5c'}),
    'altmugen-0.1.0-lighting.3': (3,'9deae97f4a47c43dbeb6408e27cdd4e0da7eaf3b',{
        'main':'6e0cf2466fe89a0dc3d339a3293d3a21335551e408716bd8ebdab3f466a696e1',
        'rf':'ef4b1c2009e8ac30be4fe5b7e99ee9fb64ab8c12c44e73788a7525361f7b9e16',
        'dongle':'aa3b74bf62affcc4e6c3843633c105ade7c1e3f2f9b9652b2bc9f377191fd422'}),
}
FACTORY_SI_HASH = '4634d9594dbea7ed1bd981a791489e8c4352279842f86e84f60c336662eccb53'
FORK_COMPONENT_VERSIONS = {'main':'7.2.2.8','rf':'1.0.4.8','dongle':'0.4.8.5'}


def fork_review(source, tag, role, sha):
    if source != 'fork':
        return 0,''
    if role == 'si-target' and sha == FACTORY_SI_HASH:
        return -1,''  # always identify this byte-exact factory component accurately
    preview=FORK_PREVIEWS.get(tag)
    if preview and sha and preview[2].get(role)==sha:
        return preview[0],preview[1]
    return 0,''


STOCK_REPO = 'AltMugen/flydigi-vader-5-pro-stock-firmware'
STOCK = {
    '7.2.2.8': (
        ('main','Main-7.2.2.8.bin','16f5c6e953fa14758bc337e9f61c5ecad75dd7a01918b7a72a66763d82a542db'),
        ('si-target','SI-3.6.0.5.ufw','4634d9594dbea7ed1bd981a791489e8c4352279842f86e84f60c336662eccb53'),
        ('rf','RF-1.0.4.8.bin','b8dae900e58b69fc6b0329bba89041042520d7aaf27860d44ca42e08a14d3eec'),
        ('dongle','Dongle-0.4.8.5.bin','3116de578957f4745b794a75a412ab9ef6d098e3da4d639889bedc4e9edd2519'),
    ),
    '7.1.5.4': (
        ('main','Main-7.1.5.4.bin','3b81a4ad188da14afd97384dae24f5bbd1e1434468a850ec5555eaf1fa3c637d'),
        ('si-target','SI-3.5.1.8.ufw','b9463b4cd73bd364144fb98997816bb52f134b8da03df2115d47f106de910005'),
        ('rf','RF-1.0.2.4.bin','bcfd943b4aa1c3f8f7fe631056f0e14483b287cab98eb49a0152bc00a2696c16'),
        ('dongle','Dongle-0.4.6.7.bin','c2f07c30f02bb844fc76bfd64abda985cfec2e340920a2cc7dc04d4a5dcc3c3a'),
    ),
}



class CatalogError(Exception):
    pass


@dataclass(frozen=True)
class Asset:
    source: str
    release: str
    role: str
    version: str
    name: str
    url: str
    release_url: str
    size: int
    sha256: str
    preview: bool = False
    sidecar_url: str = ''
    sidecar_size: int = 0
    sidecar_sha: str = ''

    def view(self):
        reviewed,commit=fork_review(self.source,self.release,self.role,self.sha256)
        if _upstream_version(self.source,self.release,self.name,self.sha256,self.size,self.role):
            commit = UPSTREAM_RELEASES[self.release][0]
        return {'key': self.url, 'source': self.source, 'release': self.release,
                'role': self.role, 'version': self.version, 'name': self.name,
                'size': self.size, 'digest': self.sha256, 'releaseUrl': self.release_url,
                'preview': self.preview, 'expectedIntegrity': bool(self.sha256),
                'reviewedPreview':reviewed,'sourceCommit':commit,'auditedUpstream':AUDITED_UPSTREAM}


STOCK_REVISIONS = {
    '7.2.2.8': {'main':'7.2.2.8','rf':'1.0.4.8','dongle':'0.4.8.5','si-target':'3.6.0.5'},
    '7.1.5.4': {'main':'7.1.5.4','rf':'1.0.2.4','dongle':'0.4.6.7','si-target':'3.5.1.8'},
}
ROLLBACK_RELEASE = '7.1.5.4 kit'

def expected_versions(source, release):
    return STOCK_REVISIONS['7.1.5.4' if source=='stock' and release==ROLLBACK_RELEASE else '7.2.2.8']

def stock_assets():
    base='https://github.com/'+STOCK_REPO+'/releases/'
    return [Asset('stock', version+' kit', role, native.KNOWN[sha][1], name,
                  base+'download/stock-'+version+'/'+name,
                  base+'tag/stock-'+version, native.KNOWN[sha][2], sha)
            for version, rows in STOCK.items() for role, name, sha in rows]


# Explicit mirror of the exact *factory* SI 3.6.0.5 image; not the fork's
# custom Main or the user's personal SI. Only this fixed asset is allowed to
# supplement otherwise incomplete stock/upstream current kits.
FACTORY_SI_MIRROR_TAG='stock-7.2.2.8'
FACTORY_SI_MIRROR_SIZE=355104
FACTORY_SI_MIRROR_NAME='SI-3.6.0.5.ufw'
FACTORY_SI_MIRROR_URL='https://github.com/'+STOCK_REPO+'/releases/download/'+FACTORY_SI_MIRROR_TAG+'/'+FACTORY_SI_MIRROR_NAME


def factory_si_mirror():
    return Asset('stock','7.2.2.8 kit','si-target','3.6.0.5',FACTORY_SI_MIRROR_NAME,FACTORY_SI_MIRROR_URL,
                 'https://github.com/'+STOCK_REPO+'/releases/tag/'+FACTORY_SI_MIRROR_TAG,FACTORY_SI_MIRROR_SIZE,FACTORY_SI_HASH)


def _url_host(url):
    p = urlsplit(url)
    if p.scheme != 'https' or p.port not in (None, 443) or p.username or p.password or p.fragment:
        raise CatalogError('Only approved HTTPS destinations are allowed')
    return p.hostname


class _Redirect(HTTPRedirectHandler):
    def __init__(self, mode):
        self.mode = mode

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = _url_host(newurl)
        # GitHub's signed release delivery is the only permitted host change.
        if self.mode != 'github-asset' or host != 'release-assets.githubusercontent.com':
            raise CatalogError('Unexpected redirect from approved source')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class DownloadCancelled(CatalogError):
    """The user cancelled this network operation; no plan may be added."""


def _check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise DownloadCancelled('Download cancelled')





def retry_read(read,cancel,progress=lambda *_:None):
    """Bounded per-request retry. Never rerun a kit or a device operation.

    No validation is retried: callers check digest, size, metadata and role
    only after the response returns. Cancellation prevents publishing a plan,
    even if a blocked socket returns after the user requested cancellation.
    """
    def request(*args):
        total=len(RETRY_DELAYS)+1
        for index in range(total):
            _check_cancel(cancel)
            try:
                value=read(*args,cancel=cancel) if read is fetch else read(*args)
                _check_cancel(cancel)
                progress(0,total)
                return value
            except Exception as error:
                _check_cancel(cancel)
                if index==total-1 or not _transient_network(error):raise
                progress(index+2,total)
                if cancel.wait(RETRY_DELAYS[index]):raise DownloadCancelled('Download cancelled')
    return request


def fetch(url, max_bytes, mode, expected_size=None, *, cancel=None):
    _check_cancel(cancel)
    host = _url_host(url)
    if host != {'github-api': 'api.github.com', 'github-asset': 'github.com', 'stock': 'api-web.cdn.flydigi.com'}[mode]:
        raise CatalogError('Unexpected source host')
    req = Request(url, headers={'User-Agent': 'Vader5-Control-Firmware-Catalog/1',
                                'Accept': 'application/vnd.github+json' if mode == 'github-api' else 'application/octet-stream'})
    opener = build_opener(_Redirect(mode))
    deadline = time.monotonic() + 30
    chunks = bytearray()
    with opener.open(req, timeout=8) as response:
        n = response.headers.get('Content-Length')
        if n is not None and (not n.isdecimal() or int(n) > max_bytes or (expected_size is not None and int(n) != expected_size)):
            raise CatalogError('Unexpected download size')
        while True:
            _check_cancel(cancel)
            if time.monotonic() > deadline:
                raise TimeoutError('Download timed out')
            chunk = response.read(min(65536, max_bytes+1-len(chunks)))
            if not chunk:
                break
            chunks.extend(chunk)
            if len(chunks) > max_bytes:
                raise CatalogError('Download exceeds size limit')
    _check_cancel(cancel)
    if expected_size is not None and len(chunks) != expected_size:
        raise CatalogError('Unexpected download size')
    return bytes(chunks)


def _digest(raw):
    if isinstance(raw, str) and raw.startswith('sha256:') and SHA.fullmatch(raw[7:]):
        return raw[7:]
    return ''


def _asset_fields(asset, base, name, cap):
    if not isinstance(asset, dict) or asset.get('name') != name or asset.get('state') != 'uploaded':
        return None
    url = base + quote(name, safe='.-')
    n = asset.get('size')
    if asset.get('browser_download_url') != url or type(n) is not int or not 1 <= n <= cap:
        return None
    return url, n, _digest(asset.get('digest'))


def github_assets(source, read=fetch):
    repo = REPOS[source]
    data = read('https://api.github.com/repos/'+repo+'/releases?per_page=10', MAX_JSON, 'github-api')
    releases = json.loads(data)
    if not isinstance(releases, list):
        raise CatalogError('Malformed release metadata')
    entries = []
    seen = set()
    for r in releases[:10]:
        if not isinstance(r, dict) or r.get('draft') or not isinstance(r.get('tag_name'), str) or not TAG.fullmatch(r['tag_name']):
            continue
        tag = r['tag_name']
        if tag in seen:
            raise CatalogError('Duplicate release tag')
        seen.add(tag)
        release = 'https://github.com/'+repo+'/releases/tag/'+tag
        base = 'https://github.com/'+repo+'/releases/download/'+tag+'/'
        raw = r.get('assets')
        if not isinstance(raw, list):
            continue
        assets = {}
        for item in raw:
            if not isinstance(item, dict) or not isinstance(item.get('name'), str):
                continue
            name = item['name']
            if name in assets:
                raise CatalogError('Duplicate release asset')
            assets[name] = item
        for name, a in assets.items():
            if not FILE.fullmatch(name):
                continue
            fields = _asset_fields(a,base,name,MAX_IMAGE)
            if not fields:
                continue
            url,n,sha = fields
            role = {'F5-Main.bin':'main','F5-RF.bin':'rf','F5-Dongle.bin':'dongle'}.get(name,'si-target')
            known = native.KNOWN.get(sha)
            reviewed,_=fork_review(source,tag,role,sha)
            version = _upstream_version(source,tag,name,sha,n,role)
            if source == 'fork':
                if reviewed > 0:
                    version = FORK_COMPONENT_VERSIONS[role]
                elif reviewed == -1 and known and n == known[2]:
                    version = known[1]
            side = _asset_fields(assets.get(name+'.json'),base,name+'.json',16384)
            if source != 'fork' or not side or not side[2]:
                side = ('',0,'')
            entries.append(Asset(source,tag,role,version,name,url,release,n,sha,bool(r.get('prerelease')),*side))
    return entries


def _check(data, size, sha):
    if len(data) != size:
        raise CatalogError('Downloaded file size differs from release metadata')
    if sha and hashlib.sha256(data).hexdigest() != sha:
        raise CatalogError('SHA-256 mismatch; file rejected')


def _atomic_write(directory, name, data):
    p = directory / name
    # Files are placed into a newly created private random directory; never replace existing contents.
    with p.open('xb') as f:
        f.write(data)
    return p


def download(asset, cache, read=fetch):
    if asset.source == 'stock':
        if asset not in stock_assets() and asset != factory_si_mirror():
            raise CatalogError('Invalid stock asset')
        mode = 'github-asset' if _url_host(asset.url)=='github.com' else 'stock'
    elif asset.source in REPOS and FILE.fullmatch(asset.name) and TAG.fullmatch(asset.release):
        mode = 'github-asset'
        base = 'https://github.com/'+REPOS[asset.source]+'/releases/download/'+asset.release+'/'
        if asset.url != base+asset.name or (asset.sidecar_url and asset.sidecar_url != base+asset.name+'.json'):
            raise CatalogError('Unexpected release asset URL')
    else:
        raise CatalogError('Invalid catalog asset')
    if not 1 <= asset.size <= MAX_IMAGE or (asset.sha256 and not SHA.fullmatch(asset.sha256)):
        raise CatalogError('Invalid catalog metadata')
    data = read(asset.url, MAX_IMAGE, mode, asset.size)
    _check(data,asset.size,asset.sha256)
    side = b''
    if asset.source == 'fork' and asset.sidecar_url and asset.sha256 and asset.sha256 not in native.KNOWN:
        side = read(asset.sidecar_url, 16384, mode, asset.sidecar_size)
        _check(side, asset.sidecar_size,asset.sidecar_sha)
        if not SHA.fullmatch(asset.sidecar_sha):
            raise CatalogError('Unverified sidecar rejected')
    # For exact reviewed upstream release assets only, provide a local declaration
    # using the release's documented version/tag provenance. The native planner
    # still treats this as custom-local and requires normal Go verify/dry-run.
    upstream_version=_upstream_version(asset.source,asset.release,asset.name,asset.sha256,asset.size,asset.role)
    if upstream_version and not side:
        side=json.dumps({'schema':'vader5-native-image-v1','model':'Flydigi Vader 5 Pro',
                         'target':asset.role,'version':upstream_version,'sha256':asset.sha256,
                         'size':asset.size,'source_commit':UPSTREAM_RELEASES[asset.release][0]}).encode()
    root = Path(cache).expanduser()
    root.mkdir(parents=True,exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='release-',dir=root))
    p = _atomic_write(directory,asset.name,data)
    if side:
        _atomic_write(directory,asset.name+'.json',side)
    ready = False
    version = asset.version
    if asset.sha256 and _allowed_origin(asset):
        try:
            checked = native.classify_file(str(p))
            ready = checked.role == asset.role and (not version or checked.version == version)
            if ready:
                version = checked.version
        except native.PlanError:
            # A matching transport digest alone never establishes compatibility.
            pass
    return {'path':str(p),'ready':ready,'version':version,'verified':bool(asset.sha256),
            'digest':hashlib.sha256(data).hexdigest(),'asset':asset.view()}


def _allowed_origin(asset):
    if asset.source == 'upstream':
        return bool(_upstream_version(asset.source, asset.release, asset.name,
                                      asset.sha256, asset.size, asset.role))
    if asset.source == 'fork':
        if asset.role == 'si-target':
            return asset.sha256 == FACTORY_SI_HASH and asset.size == FACTORY_SI_MIRROR_SIZE
        if asset.sha256 in {pins['F5-Main.bin'][0] for _,pins in UPSTREAM_RELEASES.values()}:
            return False
        known = native.KNOWN.get(asset.sha256)
        if known and known[-1] != 'custom':
            return False
        return bool(asset.sidecar_sha or fork_review(
            asset.source, asset.release, asset.role, asset.sha256)[0] > 0)
    return asset.source == 'stock'


def kit_groups(assets):
    """One group per exact source and release; missing roles remain explicit."""
    groups={}
    for asset in assets:
        groups.setdefault((asset.source,asset.release),[]).append(asset)
    result=[]
    for (source,release),rows in groups.items():
        roles=('main','si-target','rf','dongle')
        counts={role:sum(a.role==role for a in rows) for role in roles}
        eligible=[]
        for role in roles:
            if counts[role]==1:
                a=next(x for x in rows if x.role==role)
                expected=expected_versions(source,release)
                # New release sidecars may establish the component version only
                # after download. The existing native classifier must accept it then.
                if a.sha256 and _allowed_origin(a) and (a.version==expected[role] or (not a.version and role!='si-target' and a.sidecar_sha)):
                    eligible.append(a)
        review=next((a.view() for a in eligible if a.view()['reviewedPreview']>0),{})
        audited = (source == 'upstream' and release in UPSTREAM_RELEASES
                   and {a.name for a in eligible} == set(UPSTREAM_RELEASES[release][1]))
        rollback=source=='stock' and release==ROLLBACK_RELEASE
        reference=[a.view() for a in eligible if rollback and a.role in ('rf','dongle')]
        eligible=[a for a in eligible if not rollback or a.role in ('main','si-target')]
        result.append({'key':release,'source':source,'label':release.removesuffix(' kit') if source=='stock' else release,'releaseUrl':rows[0].release_url,
                       'components':[a.view() for a in eligible],
                       'missing':[role for role in roles if role not in {a.role for a in eligible} and not (rollback and role in ('rf','dongle'))],
                       'rollback':rollback,'referenceComponents':reference,
                       'auditedUpstreamRelease':audited,
                       'factoryMirrorAvailable':not rollback and source in ('stock','upstream') and 'si-target' not in {a.role for a in eligible},
                       'reviewedPreview':review.get('reviewedPreview',0),'sourceCommit':UPSTREAM_RELEASES[release][0] if audited else review.get('sourceCommit','')})
    return result


def download_kit(assets,source,release,keys,cache,read=fetch,*,include_factory_si=False):
    """Transfer chosen components atomically as a plan; no mixed sources, no writes.

    A missing component is not fetched from another release unless the caller
    explicitly opts into the single pinned factory SI mirror. Known versions and
    existing group classifier are checked again; the native planner determines
    whether an incomplete kit can update the actual installed device.
    """
    group=next((x for x in kit_groups(assets) if x['source']==source and x['key']==release),None)
    if group is None or not isinstance(keys,(list,tuple)) or not 1<=len(keys)<=4 or len(set(keys))!=len(keys):
        raise CatalogError('Invalid firmware kit selection')
    allowed={a['key'] for a in group['components']}
    if not set(keys)<=allowed:
        raise CatalogError('Mixed, unverified or incompatible firmware kit')
    if include_factory_si and not group['factoryMirrorAvailable']:
        raise CatalogError('Factory SI mirror is not available for this kit')
    selected={a.url:a for a in assets if a.source==source and a.release==release}
    downloads=[download(selected[k],cache,read) for k in keys]
    if include_factory_si:
        mirror=factory_si_mirror()
        downloaded=download(mirror,cache,read)
        if not downloaded['verified'] or downloaded['digest']!=FACTORY_SI_HASH or not downloaded['ready']:
            raise CatalogError('Factory SI mirror digest or classification mismatch')
        downloads.append(downloaded)
    expected=expected_versions(source,release)
    if not all(d['ready'] and d['version']==expected[d['asset']['role']] for d in downloads):
        raise CatalogError('Kit classification failed; nothing was added to the firmware plan')
    paths=[d['path'] for d in downloads]
    native.group_files({},paths)
    return {'paths':paths,'release':release,'source':source,'missing':[r for r in group['missing'] if not (include_factory_si and r=='si-target')],
            'factoryMirror':bool(include_factory_si),'components':[d['asset'] for d in downloads]}
