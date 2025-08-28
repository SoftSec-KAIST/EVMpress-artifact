import json
import os
import sys
import yaml

#### DO **NOT** directly fix these variables. Use configuration file instead.

compile_dir = ''

####

def init(config_path):
    global compile_dir

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    compile_dir = config['compile_dir']

def decide(old_value, new_value):
    if new_value == '':
        return old_value
    else:
        return int(new_value)

def recover_src_map(src_map):
    tokens = src_map.split(';')
    src_map = []
    prev_s = -1
    prev_l = -1
    prev_f = -1
    for token in tokens:
        fields = token.split(':')
        while len(fields) < 3:
            fields.append('') # placeholders
        s = decide(prev_s, fields[0])
        prev_s = s
        l = decide(prev_l, fields[1])
        prev_l = l
        f = decide(prev_f, fields[2])
        prev_f = f
        src_map.append((s, l, f))
    return src_map

def main(config_path, addr):
    init(config_path)
    compile_path = os.path.join(compile_dir, '%s-out.json' % addr)
    with open(compile_path) as f:
        info = json.loads(f.read())
    contract_info = info['contracts']
    with open('./debug.source_map.log', 'w') as f:
        for src_name, src_info in contract_info.items():
            for con_name, con_info in src_info.items():
                evm_info = con_info['evm']
                if evm_info['bytecode']['object'] == '':
                    continue
                bytecode = evm_info['bytecode']['sourceMap']
                deployed = evm_info['deployedBytecode']['sourceMap']
                print('=== %s ===' % src_name, file=f)
                print(' ----> %s <----' % con_name, file=f)
                print('  [*] Deploy code', file=f)
                src_map = recover_src_map(bytecode)
                for s, l, n in src_map:
                    print('%d, %d, %d' % (s, l, n), file=f)
                print('  [*] Runtime code', file=f)
                src_map = recover_src_map(deployed)
                for s, l, n in src_map:
                    print('%d, %d, %d' % (s, l, n), file=f)

if __name__ == '__main__':
    config_path = sys.argv[1]
    addr = sys.argv[2]
    main(config_path, addr)
