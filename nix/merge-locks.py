#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Write one Cargo.lock listing the external packages of several locks.

The result only names what to vendor; no Cargo build resolves against it.
"""
import json
import sys
import tomllib

output, *locks = sys.argv[1:]
packages = {}
for lock in locks:
    with open(lock, 'rb') as file:
        for package in tomllib.load(file).get('package', []):
            if 'source' in package:
                key = (package['name'], package['version'], package['source'])
                packages[key] = package.get('checksum')

with open(output, 'w') as file:
    file.write('version = 4\n')
    for (name, version, source), checksum in sorted(packages.items()):
        file.write(f'\n[[package]]\nname = {json.dumps(name)}\nversion = {json.dumps(version)}\n'
                   f'source = {json.dumps(source)}\n')
        if checksum:
            file.write(f'checksum = {json.dumps(checksum)}\n')
