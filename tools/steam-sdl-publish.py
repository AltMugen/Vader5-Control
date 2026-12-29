#!/usr/bin/env python3
"""Offline Steam SDL channel release preparation. Never uploads anything."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'qt'))
from vader5qt import steam_sdl_channel as channel


def meta(path):
    raw = path.read_bytes()
    if not raw or len(raw)>channel.MAX_BUNDLE:
        raise ValueError(f'wrong file size: {path.name}')
    return {'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def emit(value):
    print(json.dumps(value,indent=2,sort_keys=True))


def pack(args):
    folder = Path(args.bundle_dir)
    target = Path(args.output)
    if target.name != channel.bundle_filename(args.platform,args.version):
        raise ValueError('output name must match the fixed channel asset')
    records = {name:meta(folder/name) for name in sorted(channel.FILES[args.platform])}
    with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED) as out:
        for name in records:
            out.write(folder/name,name)
    entry = {'version':args.version,'status':'active','files':records,'bundle':meta(target)}
    if args.platform == 'linux-x86_64':
        if not args.affected:
            raise ValueError('--affected stock SDL revision required for Linux')
        entry['affected']=args.affected
    elif args.affected:
        raise ValueError('--affected only applies to Linux')
    platform_entries = {p:{'version':1,'status':'retired'} for p in channel.PLATFORMS}
    platform_entries[args.platform] = entry
    channel.validate_payload({'schema':1,'sequence':1,'platforms':platform_entries})
    emit(entry)


def _sign_value(value, key_path, output):
    key = Path(key_path).resolve()
    # Refuse keys within this checkout; no exposure of key bytes.
    checkout = Path(__file__).resolve().parents[1]
    if checkout == key or checkout in key.parents:
        raise ValueError('publisher private key must stay outside repository')
    body = json.dumps(value,sort_keys=True,separators=(',',':')).encode()
    signature = subprocess.run(['openssl','dgst','-sha256','-sign',str(key)],input=body,capture_output=True,check=True).stdout
    envelope = json.dumps({'payload':base64.b64encode(body).decode(), 'signature':base64.b64encode(signature).decode()},sort_keys=True).encode()+b'\n'
    channel.parse_catalog(envelope)  # verifies key matches production public pin
    target = Path(output)
    if target.name != 'catalog.json':
        raise ValueError('signed output must be named catalog.json')
    with target.open('xb') as f:
        f.write(envelope)
    print(f'Verified signed catalog sequence {value["sequence"]}: {target}')


def sign(args):
    source = Path(args.manifest)
    value = channel.validate_payload(channel.strict_json(source.read_bytes()))
    if args.previous:
        previous = channel.parse_catalog(Path(args.previous).read_bytes())
        if value['sequence'] <= previous['sequence']:
            raise ValueError('sequence must increase')
        channel.Catalog(Path('.'))._accept([previous],value)
    _sign_value(value,args.private_key,args.output)


def retire(args):
    previous = channel.parse_catalog(Path(args.previous).read_bytes())
    value = channel.retirement_policy(previous,args.platform)
    _sign_value(value,args.private_key,args.output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation',required=True)
    pack_parser = sub.add_parser('pack',help='create one independent platform zip and print catalog entry')
    pack_parser.add_argument('--platform',required=True,choices=channel.PLATFORMS)
    pack_parser.add_argument('--version',required=True,type=int)
    pack_parser.add_argument('--bundle-dir',required=True)
    pack_parser.add_argument('--output',required=True)
    pack_parser.add_argument('--affected')
    pack_parser.set_defaults(run=pack)
    sign_parser = sub.add_parser('sign',help='sign and locally verify catalog with owner key')
    sign_parser.add_argument('--private-key',required=True)
    sign_parser.add_argument('--manifest',required=True)
    sign_parser.add_argument('--previous',help='last signed catalog; validate monotonic policy')
    sign_parser.add_argument('--output',required=True)
    sign_parser.set_defaults(run=sign)
    retire_parser=sub.add_parser('retire',help='retire one or both platforms without rebuilding any binary')
    retire_parser.add_argument('--previous',required=True)
    retire_parser.add_argument('--platform',required=True,choices=(*channel.PLATFORMS,'all'))
    retire_parser.add_argument('--private-key',required=True)
    retire_parser.add_argument('--output',required=True)
    retire_parser.set_defaults(run=retire)
    verify_parser=sub.add_parser('verify',help='validate an existing production-signed catalog')
    verify_parser.add_argument('catalog')
    verify_parser.set_defaults(run=lambda args:emit(channel.parse_catalog(Path(args.catalog).read_bytes())))
    args=parser.parse_args()
    args.run(args)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,TypeError,subprocess.CalledProcessError) as error:
        print(f'Error: {error}',file=sys.stderr)
        sys.exit(1)
