import json
import multiprocessing
import os
import sys
import traceback
import yaml

#### DO **NOT** directly fix these variables. Use configuration file instead.

compile_addr_path = ''
bytecheck_addr_path = ''
bytecode_dir = ''
source_dir = ''
compile_dir = ''

seq = True
exc = True
num_procs = 0

####

err_f = open('err.txt', 'w')

def init(config_path):
    global compile_addr_path, bytecheck_addr_path, bytecode_dir, source_dir, compile_dir, seq, exc, num_procs

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    compile_addr_path = config['compile_addr_path']
    bytecheck_addr_path = config['bytecheck_addr_path']
    bytecode_dir = config['bytecode_dir']
    source_dir = config['source_dir']
    compile_dir = config['compile_dir']
    seq = config['seq']
    exc = config['exc']
    num_procs = config['num_procs']

def load_addrs():
    addrs = []
    with open(compile_addr_path) as f:
        for line in f.readlines():
            line = line.strip()
            bc_hash, addr = line.split(': ')
            addrs.append((bc_hash, addr))
    return addrs

def load_bytecode(bc_hash):
    bytecode_path = '%s/%s.hex' % (bytecode_dir, bc_hash)
    with open(bytecode_path) as f:
        bytecode = f.read().strip()
    assert bytecode.startswith('0x')
    return bytecode[2:]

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

def find_main_contract_info(info, main_contract_name):
    for src_name, src_info in info['contracts'].items():
        for contract_name, contract_info in src_info.items():
            if contract_name == main_contract_name:
                return contract_info
    assert False, 'No main contract'

def filter_auxdata(bytecode):
    auxdata_length = int(bytecode[-4:], 16)
    bytecode = bytecode[:-auxdata_length*2-4]
    return bytecode

def flatten_imm_refs(refs):
    res = []
    for _, ref_info in refs.items():
        res += ref_info
    res.sort(key=lambda x: x['start'])
    return res

def flatten_link_refs(refs):
    res = []
    for src_name, src_info in refs.items():
        for lib_name, lib_info in src_info.items():
            res += lib_info
    res.sort(key=lambda x: x['start'])
    return res

def replace_refs(obj, link_refs):
    obj_idx = 0
    link_ref_idx = 0
    tokens = obj.split('_')
    obj = ''
    for token in tokens:
        if token == '':
            continue
        elif ':' in token: # old-style reference
            link_ref = link_refs[link_ref_idx]
            link_ref_idx += 1
            assert link_ref['start'] == obj_idx # for sure
            assert link_ref['length'] == 20
            obj += '00' * link_ref['length']
            obj_idx += link_ref['length']
        elif '$' in token: # new-style reference
            link_ref = link_refs[link_ref_idx]
            link_ref_idx += 1
            assert link_ref['start'] == obj_idx # for sure
            assert link_ref['length'] == 20
            obj += '00' * link_ref['length']
            obj_idx += link_ref['length']
        else: # regular bytecode
            obj += token
            obj_idx += len(token) // 2
    return obj

def normalize_bytecode(obj, imm_refs, link_refs):
    obj = replace_refs(obj, link_refs)

    refs = []
    refs += imm_refs
    refs += link_refs
    refs.sort(key=lambda x: x['start'])
    refs = refs[::-1]

    tokens = []
    for ref in refs:
        rest = obj[ref['start'] * 2 + ref['length'] * 2:]
        tokens.append(rest)
        tokens.append('REFERENCE_%d' % ref['length'])
        obj = obj[:ref['start'] * 2]
    tokens.append(obj)
    tokens = tokens[::-1]
    return tokens

def collect_all_data(assembly, data):
    for key in assembly:
        if key == '.data':
            for kkey in assembly[key]:
                if len(kkey) < 2:
                    if kkey == '0':
                        collect_all_data(assembly[key][kkey], data)
                else:
                    data.append(assembly[key][kkey])
        elif key == '.auxdata':
            data.append(assembly[key])

def filter_auxdata(bytecode):
    auxdata_length = int(bytecode[-4:], 16)
    bytecode = bytecode[:-auxdata_length*2-4]
    return bytecode

def remove_data(assembly, obj):
    data = []
    collect_all_data(assembly, data)
    if len(data) == 0:
        obj = filter_auxdata(obj)
        return obj
    else:
        positions = []
        for item in data:
            if item in obj:
                positions.append(obj.index(item))
        if len(positions) == 0:
            return obj
        else:
            min_pos = min(positions)
            return obj[:min_pos]

def get_bytecode_info(info):
    evm_info = info['evm']
    deployed_bytecode = evm_info['deployedBytecode']
    assert deployed_bytecode['object'] != '', 'No bytecode in info'
    obj = deployed_bytecode['object']
    assembly = evm_info['legacyAssembly']
    obj = remove_data(assembly, obj)
    if 'immutableReferences' in deployed_bytecode:
        imm_refs = deployed_bytecode['immutableReferences']
        imm_refs = flatten_imm_refs(imm_refs)
    else:
        imm_refs = []
    link_refs = deployed_bytecode['linkReferences']
    link_refs = flatten_link_refs(link_refs)
    normalized_bytecode = normalize_bytecode(obj, imm_refs, link_refs)
    return normalized_bytecode

def compare_bytecode(bytecode, normalized_bytecode):
    bytecode_idx = 0
    for token in normalized_bytecode:
        if token.startswith('REFERENCE'):
            length = int(token.split('_')[1])
            bytecode_idx += length * 2
        else:
            code = bytecode[bytecode_idx:bytecode_idx+len(token)]
            assert token == code
            bytecode_idx += len(token)

def is_proxy(bytecode):
    return bytecode[:2] in ['36', '3d']

def check_bytecode(bc_hash, addr):
    bytecode = load_bytecode(bc_hash)
    if is_proxy(bytecode):
        assert False, 'Proxy'
    src = load_src(addr)
    info = load_info(addr)
    main_contract_name = src['ContractName']
    main_contract_info = find_main_contract_info(info, main_contract_name)
    normalized_bytecode = get_bytecode_info(main_contract_info)
    compare_bytecode(bytecode, normalized_bytecode)
    return bc_hash, addr

def run(arg):
    bc_hash, addr = arg
    if exc:
        return check_bytecode(bc_hash, addr)
    else:
        try:
            return check_bytecode(bc_hash, addr)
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
        new_addrs = []
        with multiprocessing.Pool(num_procs) as pool:
            for res in pool.imap_unordered(run, addrs):
                cnt += 1
                if cnt % 1000 == 0:
                    print('[*] Current: %d' % cnt)
                if res is not None:
                    new_addrs.append(res)

        with open(bytecheck_addr_path, 'w') as f:
            for res in new_addrs:
                f.write('%s: %s\n' % res)

if __name__ == '__main__':
    config_path = sys.argv[1]
    main(config_path)
