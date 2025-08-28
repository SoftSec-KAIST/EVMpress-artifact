import json
import multiprocessing
import os
import sys
import yaml

#### DO **NOT** directly fix these variables. Use configuration file instead.

bytecode_addr_path = ''
compile_addr_path = ''
compile_dir = ''

seq = False
num_procs = 0

####

def init(config_path):
    global bytecode_addr_path, compile_addr_path, compile_dir, seq, num_procs

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    bytecode_addr_path = config['bytecode_addr_path']
    compile_addr_path = config['compile_addr_path']
    compile_dir = config['compile_dir']
    seq = config['seq']
    num_procs = config['num_procs']

def load_addrs():
    addrs = []
    with open(bytecode_addr_path) as f:
        for line in f.readlines():
            line = line.strip()
            bc_hash, addr = line.split(': ')
            addrs.append((bc_hash, addr))
    return addrs

def check_compiled(item):
    bc_hash, addr = item
    compile_path = os.path.join(compile_dir, '%s-out.json' % addr)
    if os.path.exists(compile_path):
        return bc_hash, addr
    return None

def run(addrs):
    if seq:
        for item in addrs:
            check_compiled(item)
            break
    else:
        new_addrs = []
        with multiprocessing.Pool(num_procs) as pool:
            for res in pool.imap_unordered(check_compiled, addrs):
                if res is not None:
                    bc_hash, addr = res
                    new_addrs.append((bc_hash, addr))
        with open(compile_addr_path, 'w') as f:
            for bc_hash, addr in new_addrs:
                f.write('%s: %s\n' % (bc_hash, addr))

def main(config_path):
    init(config_path)
    addrs = load_addrs()
    run(addrs)

if __name__ == '__main__':
    config_path = sys.argv[1]
    main(config_path)
