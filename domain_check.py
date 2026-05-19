#!/usr/bin/env python3
"""
domain_check.py — Bulk availability checker.

Two-phase strategy:
  Phase 1: Cloudflare DoH NXDOMAIN check (fast pre-filter)
  Phase 2: RDAP authoritative check where available

Usage:
    python domain_check.py < candidates.txt > results.jsonl
    python domain_check.py name.tld name2.tld ...
    python domain_check.py --file candidates.txt --tlds io,ai,com

Input format (one per line):
    just_name      (will check io+ai+com)
    name.tld       (check specific tld)
"""

import socket
import ssl
import urllib.request
import urllib.error
import json
import sys
import time
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

DOH_URL = "https://cloudflare-dns.com/dns-query"

# Windows often lacks Python's CA bundle; for availability-checking (no auth)
# unverified context is acceptable. Public RDAP endpoints are read-only.
SSL_CTX = ssl._create_unverified_context()

# RDAP endpoints per registry (per IANA bootstrap as of 2026)
RDAP_ENDPOINTS = {
    'com':    'https://rdap.verisign.com/com/v1/domain/',
    'net':    'https://rdap.verisign.com/net/v1/domain/',
    'io':     'https://rdap.identitydigital.services/rdap/domain/',
    'ai':     'https://rdap.nic.ai/domain/',
    'shop':   'https://rdap.identitydigital.services/rdap/domain/',
    'store':  'https://rdap.identitydigital.services/rdap/domain/',
    'online': 'https://rdap.identitydigital.services/rdap/domain/',
    'site':   'https://rdap.identitydigital.services/rdap/domain/',
    'xyz':    'https://rdap.centralnic.com/xyz/domain/',
}

def dns_check(domain, timeout=4.0):
    """Cloudflare DoH. True=NXDOMAIN (likely available), False=resolves, None=error."""
    url = f"{DOH_URL}?name={domain}&type=A"
    req = urllib.request.Request(url, headers={'Accept': 'application/dns-json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
            data = json.loads(resp.read())
            return data.get('Status') == 3  # NXDOMAIN
    except Exception:
        return None


def rdap_check(name, tld, timeout=8.0):
    """RDAP. True=404 available, False=200 taken, None=can't check."""
    endpoint = RDAP_ENDPOINTS.get(tld)
    if not endpoint:
        return None
    url = f"{endpoint}{name}.{tld}"
    req = urllib.request.Request(url, headers={'Accept': 'application/rdap+json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
            return False  # 200 = exists
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return True
        if e.code in (429, 503):
            return None  # rate-limited
        return None
    except Exception:
        return None


def check_domain(domain_str):
    if '.' not in domain_str:
        return {'domain': domain_str, 'error': 'no_tld'}
    name, _, tld = domain_str.rpartition('.')

    dns_free = dns_check(domain_str)

    # Only RDAP-check if DNS suggests likely free (saves API calls)
    rdap_free = None
    if dns_free is True:
        rdap_free = rdap_check(name, tld)

    if rdap_free is True:
        available, conf = True, 'high'
    elif rdap_free is False:
        available, conf = False, 'high'
    elif dns_free is True:
        available, conf = True, 'medium'  # DNS NXDOMAIN, no RDAP confirm
    elif dns_free is False:
        available, conf = False, 'medium'  # resolves; could be parked
    else:
        available, conf = None, 'unknown'

    return {
        'domain': domain_str,
        'available': available,
        'confidence': conf,
        'dns_free': dns_free,
        'rdap_free': rdap_free,
    }


def check_batch(domains, max_workers=30):
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = {ex.submit(check_domain, d): d for d in domains}
        done = 0
        for f in as_completed(futures):
            done += 1
            try:
                results.append(f.result())
            except Exception as e:
                results.append({'domain': futures[f], 'error': str(e)})
            if done % 50 == 0:
                print(f"  ... {done}/{len(domains)} checked", file=sys.stderr, flush=True)
    return results


def expand_names_to_domains(names, tlds):
    """If line has no dot, expand to <name>.<tld> for each tld."""
    out = []
    for name in names:
        name = name.strip().lower()
        if not name:
            continue
        if '.' in name:
            out.append(name)
        else:
            for t in tlds:
                out.append(f"{name}.{t}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--file', help='Read names from file (one per line)')
    parser.add_argument('--tlds', default='io,ai,com', help='Comma-separated TLDs to expand bare names to')
    parser.add_argument('--workers', type=int, default=30)
    parser.add_argument('--out', help='Write results to file (JSONL)')
    parser.add_argument('names', nargs='*', help='Domain or bare names')
    args = parser.parse_args()

    names = list(args.names)
    if args.file:
        with open(args.file, encoding='utf-8') as f:
            names.extend([l.strip() for l in f if l.strip()])
    if not names and not sys.stdin.isatty():
        names.extend([l.strip() for l in sys.stdin if l.strip()])

    if not names:
        print("No names given", file=sys.stderr)
        sys.exit(1)

    tlds = [t.strip() for t in args.tlds.split(',') if t.strip()]
    domains = expand_names_to_domains(names, tlds)
    domains = list(dict.fromkeys(domains))  # dedup, preserve order

    print(f"Checking {len(domains)} domains with {args.workers} workers...", file=sys.stderr, flush=True)
    t0 = time.time()
    results = check_batch(domains, max_workers=args.workers)
    elapsed = time.time() - t0

    out_lines = [json.dumps(r) for r in results]
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write('\n'.join(out_lines))
    else:
        print('\n'.join(out_lines))

    avail = sum(1 for r in results if r.get('available') is True)
    taken = sum(1 for r in results if r.get('available') is False)
    unk = sum(1 for r in results if r.get('available') is None)
    print(f"\nDone in {elapsed:.1f}s — {avail} available, {taken} taken, {unk} unknown",
          file=sys.stderr)


if __name__ == '__main__':
    main()
