#!/usr/bin/env python3
"""Validate and update the custom odhcpd pin used by bpi-r4-pro-8x."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/bpi-r4-pro-8x/0003-odhcpd-ndp-relay-fork.patch'
README = ROOT / 'README.md'
REPO = 'neobar/odhcpd'
BRANCH = 'codex/ndp-relay'
ARCHIVE = f'https://github.com/{REPO}/archive/{{sha}}.tar.gz'


def parse_pin(patch, readme):
    version = re.search(r'^\+PKG_VERSION:=(\d{4})\.(\d{2})\.(\d{2})~([0-9a-f]{8})$', patch, re.M)
    source = re.search(r'^\+PKG_SOURCE:=odhcpd-\$\(PKG_VERSION\)\.tar\.gz$', patch, re.M)
    url = re.search(
        rf'^\+PKG_SOURCE_URL:=https://github\.com/{re.escape(REPO)}/archive/'
        r'([0-9a-f]{40})\.tar\.gz\?$', patch, re.M)
    digest = re.search(r'^\+PKG_HASH:=([0-9a-f]{64})$', patch, re.M)
    transform = re.search(
        r"^\+TAR_OPTIONS\+= --transform 's,\^odhcpd-([0-9a-f]{40}),odhcpd-\$\(PKG_VERSION\),'$",
        patch, re.M)
    pinned = re.search(r'固定提交 `([0-9a-f]{8})`', readme)
    if not all((version, source, url, digest, transform, pinned)):
        raise ValueError('odhcpd pin is missing or malformed')
    sha = url.group(1)
    date = f'{version.group(1)}.{version.group(2)}.{version.group(3)}'
    return {
        'date': date,
        'sha': sha,
        'hash': digest.group(1),
        'version': f'{date}~{version.group(4)}',
        'transform': transform.group(1),
        'readme': pinned.group(1),
    }


def validate(patch, readme):
    pin = parse_pin(patch, readme)
    problems = []
    if pin['version'].split('~', 1)[1] != pin['sha'][:8]:
        problems.append('PKG_VERSION does not match the archive SHA')
    if pin['transform'] != pin['sha']:
        problems.append('TAR_OPTIONS transform does not match the archive SHA')
    if pin['readme'] != pin['sha'][:8]:
        problems.append('README pin does not match the archive SHA')
    if problems:
        raise ValueError('; '.join(problems))
    return pin


def update_texts(patch, readme, sha, date, digest):
    if not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise ValueError('invalid commit SHA')
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
        raise ValueError('invalid commit date')
    if not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('invalid archive digest')
    version = f'{date.replace("-", ".")}~{sha[:8]}'
    patch = re.sub(r'(?m)^\+PKG_VERSION:=.*$', f'+PKG_VERSION:={version}', patch)
    patch = re.sub(r'(?m)^\+PKG_SOURCE_URL:=.*$',
                   f'+PKG_SOURCE_URL:={ARCHIVE.format(sha=sha)}?', patch)
    patch = re.sub(r'(?m)^\+PKG_HASH:=.*$', f'+PKG_HASH:={digest}', patch)
    patch = re.sub(r"(?m)^\+TAR_OPTIONS\+= --transform 's,\^odhcpd-[0-9a-f]{40},",
                   f"+TAR_OPTIONS+= --transform 's,^odhcpd-{sha},", patch)
    readme = re.sub(r'固定提交 `[0-9a-f]{8}`', f'固定提交 `{sha[:8]}`', readme)
    return patch, readme


def remote_head():
    result = subprocess.run(
        ['git', 'ls-remote', f'https://github.com/{REPO}.git', f'refs/heads/{BRANCH}'],
        check=True, capture_output=True, text=True)
    fields = result.stdout.strip().split()
    if not fields:
        raise RuntimeError('could not find the custom odhcpd branch on GitHub')
    return fields[0]


def remote_date(sha):
    request = urllib.request.Request(
        f'https://api.github.com/repos/{REPO}/commits/{sha}',
        headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'firmware_builder'})
    token = os.environ.get('GITHUB_TOKEN')
    if token:
        request.add_header('Authorization', f'Bearer {token}')
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)['commit']['committer']['date'][:10]


def tarball_sha256(sha):
    digest = hashlib.sha256()
    with urllib.request.urlopen(ARCHIVE.format(sha=sha), timeout=300) as response:
        while chunk := response.read(1 << 16):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='validate the current pin')
    parser.add_argument('--update', action='store_true',
                        help='update the pin to the current custom branch head')
    parser.add_argument('--print-sha', action='store_true',
                        help='print the pinned full commit SHA')
    args = parser.parse_args(argv)
    patch = PATCH.read_text()
    readme = README.read_text()
    pin = validate(patch, readme)
    if args.print_sha:
        print(pin['sha'])
        return 0
    if args.update:
        sha = remote_head()
        if sha == pin['sha']:
            print(f'already at {sha}')
            return 0
        date = remote_date(sha)
        digest = tarball_sha256(sha)
        new_patch, new_readme = update_texts(patch, readme, sha, date, digest)
        validate(new_patch, new_readme)
        PATCH.write_text(new_patch)
        README.write_text(new_readme)
        print(f'updated {pin["sha"]} -> {sha} ({date})')
        return 0
    print(f'pinned {pin["sha"]} ({pin["version"]})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
