import hashlib
import os
import sys
import yaml

#### DO **NOT** directly fix these variables. Use configuration file instead.

addr_list_path = ''
bigquery_dir = ''
bytecode_dir = ''

####

def init(config_path):
    global addr_list_path, bigquery_dir, bytecode_dir

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    addr_list_path = config['addr_list_path']
    bigquery_dir = config['bigquery_dir']
    bytecode_dir = config['bytecode_dir']

    # Init directories
    os.system('mkdir -p %s' % bytecode_dir)

def load_bigquery_data():
    data = {}
    for name in os.listdir(bigquery_dir):
        res_path = os.path.join(bigquery_dir, name)
        with open(res_path) as f:
            lines = f.readlines()
        lines = lines[1:]
        for line in lines:
            tokens = line.split(',') # address list (comma-separated), bytecode
            bytecode = tokens.pop()
            hasher = hashlib.sha1()
            hasher.update(bytecode.encode())
            bc_hash = hasher.hexdigest()
            addrs = list(map(lambda x: x.replace('"', ''), tokens))
            addrs.sort()
            if bc_hash in data:
                print(data[bc_hash])
                print(addrs)
                sys.exit(-1)
            data[bc_hash] = bytecode, addrs # use a hash of bytecode, not an address, as a key
    return data

def save_bytecodes(data):
    for bc_hash, (bytecode, _) in data.items():
        file_name = os.path.join(bytecode_dir, '%s.hex' % bc_hash)
        with open(file_name, 'w') as f:
            f.write(bytecode)

def save_addr_list(data):
    with open(addr_list_path, 'w') as f:
        for bc_hash, (_, addrs) in data.items():
            f.write('%s: ' % bc_hash)
            f.write('%s\n' % ', '.join(addrs))

def main(config_path):
    init(config_path)
    data = load_bigquery_data()
    save_bytecodes(data)
    save_addr_list(data)

if __name__ == '__main__':
    config_path = sys.argv[1]
    main(config_path)
