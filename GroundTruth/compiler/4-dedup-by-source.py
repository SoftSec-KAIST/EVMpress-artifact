import json
import multiprocessing
import os
import re
import sys
import traceback
import yaml

#### DO **NOT** directly fix these variables. Use configuration file instead.

bytecheck_addr_path = ''
dedup_source_addr_path = ''
source_dir = ''

seq = True
exc = True
num_procs = 0

####

err_f = open('err.txt', 'w')

def init(config_path):
    global bytecheck_addr_path, dedup_source_addr_path, source_dir, seq, exc, num_procs

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    bytecheck_addr_path = config['bytecheck_addr_path']
    dedup_source_addr_path = config['dedup_source_addr_path']
    source_dir = config['source_dir']
    seq = config['seq']
    exc = config['exc']
    num_procs = config['num_procs']

def load_addrs():
    addrs = []
    with open(bytecheck_addr_path) as f:
        for line in f.readlines():
            line = line.strip()
            bc_hash, addr = line.split(': ')
            addrs.append((bc_hash, addr))
    return addrs

def load_src(addr):
    src_path = '%s/%s.json' % (source_dir, addr)
    with open(src_path) as f:
        src = json.loads(f.read())
    return src

def remove_comments(src):
    # remove single line comments
    src = re.sub(r'//.*', '', src)
    # remove multi line comments
    src = re.sub(r'/\*.*?\*/', '', src, flags=re.DOTALL)
    return src

def remove_whitespace(src):
    src = ''.join(src.split())
    return src

def merge_source(src):
    src = remove_comments(src)
    src = remove_whitespace(src)
    return src

def dedup_source(bc_hash, addr):
    src = load_src(addr)
    src = src['SourceCode']
    src = merge_source(src)
    hashed_src = hash(src)
    return bc_hash, addr, hashed_src

def run(arg):
    bc_hash, addr = arg
    if exc:
        return dedup_source(bc_hash, addr)
    else:
        try:
            return dedup_source(bc_hash, addr)
        except Exception as e:
            src = load_src(addr)
            ver = src['CompilerVersion']
            err_kind = str(e).replace('\n', ' ')
            trace = traceback.format_exc().replace('\n', ' ')
            err_msg = f'{addr} - {ver}: error => {err_kind} ({trace})'
            err_f.write(err_msg + '\n')
            return None

def main(config_path):
    init(config_path)
    addrs = load_addrs()
    if seq:
        for addr in addrs:
            run(addr)
    else:
        cnt = 0
        dedup = {}
        with multiprocessing.Pool(num_procs) as pool:
            for res in pool.imap_unordered(run, addrs):
                cnt += 1
                if cnt % 1000 == 0:
                    print('[*] Current: %d' % cnt)
                if res is not None:
                    bc_hash, addr, bc_norm = res
                    if bc_norm not in dedup:
                        dedup[bc_norm] = []
                    dedup[bc_norm].append((bc_hash, addr))

        with open(dedup_source_addr_path, 'w') as f:
            for _, dups in dedup.items():
                f.write('%s: %s\n' % dups[0])

if __name__ == '__main__':
    config_path = sys.argv[1]
    main(config_path)
