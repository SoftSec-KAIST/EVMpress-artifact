import json
import multiprocessing
import os
import sys
import traceback
import yaml
import glob

from ast_cache import ASTCache
from type_resolver import TypeResolver
from ast_map import ASTMap
from src_id_map import SourceIdMap
from binary_info import BinaryInfo
from func_gt import FuncGT

#### DO **NOT** directly fix these variables. Use configuration file instead.

addr_path = ''
source_dir = ''
compile_dir = ''
gt_dir = ''

seq = True
exc = True
num_procs = 0

####

err_f = open('err.txt', 'w')

def init(config_path):
    global addr_path, source_dir, compile_dir, gt_dir, seq, exc, num_procs

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    addr_path = config['addr_path']
    source_dir = config['source_dir']
    compile_dir = config['compile_dir']
    gt_dir = config['gt_dir']
    seq = config['seq']
    exc = config['exc']
    num_procs = config['num_procs']

    # Init directories
    os.system('mkdir -p %s' % gt_dir)

def load_addrs():
    addrs = []
    if os.path.isdir(addr_path):
        for hex_path in glob.glob('%s/*.hex' % addr_path):
            addr = os.path.basename(hex_path).split('.')[0]
            addrs.append(addr)
    else:
        with open(addr_path) as f:
            for line in f.readlines():
                addr = line.strip()
                #addr = addr.split(': ')[1]
                addrs.append(addr)
    return addrs

def load_src(addr):
    src_path = '%s/%s.json' % (source_dir, addr)
    with open(src_path) as f:
        src = json.loads(f.read())
    return src

def load_info(addr):
    info_path = '%s/%s-out.json' % (compile_dir, addr)
    with open(info_path) as f:
        info = json.loads(f.read())
    return info

def save_gt(addr, gt):
    gt_path = '%s/%s.json' % (gt_dir, addr)
    with open(gt_path, 'w') as f:
        f.write(json.dumps(gt))

def build_gt(addr):
    src = load_src(addr)
    info = load_info(addr)
    main_contract = src['ContractName']
    cache = ASTCache(info, main_contract)
    resolver = TypeResolver(cache)
    ast_map = ASTMap(cache, resolver)
    src_id_map = SourceIdMap(src, info, main_contract)
    bin_info = BinaryInfo(addr, src_id_map, info, main_contract)
    gt_builder = FuncGT(ast_map, bin_info)
    gt = gt_builder.gt
    save_gt(addr, gt)

def run(addr):
    if exc:
        build_gt(addr)
    else:
        try:
            build_gt(addr)
        except Exception as e:
            src = load_src(addr)
            ver = src['CompilerVersion']
            err_kind = str(e).replace('\n', ' ')
            trace = traceback.format_exc().replace('\n', ' ')
            err_msg = f'{addr} - {ver}: error => {err_kind} ({trace})'
            err_f.write(err_msg + '\n')

def main(config_path):
    init(config_path)
    addrs = load_addrs()
    if seq:
        for addr in addrs:
            run(addr)
    else:
        cnt = 0
        with multiprocessing.Pool(80) as pool:
            for _ in pool.imap_unordered(run, addrs):
                cnt += 1
                if cnt % 1000 == 0:
                    print('[*] Current: %d' % cnt)

if __name__ == '__main__':
    config_path = sys.argv[1]
    main(config_path)
