import json
import os
import sys
import yaml
from evmdasm import EvmBytecode

#### DO **NOT** directly fix these variables. Use configuration file instead.

compile_dir = ''

####

def init(config_path):
    global compile_dir

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    compile_dir = config['compile_dir']

def flattening_link_refs(link_refs):
    refs = []
    for src_name, src_info in link_refs.items():
        for lib_name, refs in src_info.items():
            refs += refs
    refs.sort(key=lambda x: x['start'])
    return refs

def link_with_dummy_refs(bytecode, link_refs):
    byte_idx = 0
    ref_idx = 0

    tokens = bytecode.split('_')
    linked = ''
    for token in tokens:
        if token == '':
            continue
        elif ':' in token: # old-style reference
            ref = link_refs[ref_idx]
            ref_idx += 1
            assert ref['start'] == byte_idx # for sure
            linked += '0' * 2 * ref['length'] # dummy link
            byte_idx += ref['length']
        elif '$' in token: # new-style reference
            ref = link_refs[ref_idx]
            ref_idx += 1
            assert ref['start'] == byte_idx # for sure
            linked += '0' * 2 * ref['length'] # dummy link
            byte_idx += ref['length']
        else: # regular bytecode
            linked += token
            byte_idx += len(token) // 2
    return linked

def link_bytecode(bytecode):
    refs = flattening_link_refs(bytecode['linkReferences'])
    linked = link_with_dummy_refs(bytecode['object'], refs)
    return linked

def disassemble(bytecode):
    disassembler = EvmBytecode('0x' + bytecode)
    instrs = disassembler.disassemble()
    return instrs

def main(config_path, addr):
    init(config_path)
    compile_path = os.path.join(compile_dir, '%s-out.json' % addr)
    with open(compile_path) as f:
        info = json.loads(f.read())
    contract_info = info['contracts']
    with open('./debug.disasm.log', 'w') as f:
        for src_name, src_info in contract_info.items():
            for con_name, con_info in src_info.items():
                evm_info = con_info['evm']
                bytecode = evm_info['bytecode']
                deployed = evm_info['deployedBytecode']
                if bytecode['object'] == '':
                    continue
                print('=== %s ===' % src_name, file=f)
                print(' ----> %s <----' % con_name, file=f)
                print('  [*] Deploy code', file=f)
                instrs = disassemble(link_bytecode(bytecode))
                for instr in instrs:
                    print(instr, file=f)
                print('  [*] Runtime code', file=f)
                instrs = disassemble(link_bytecode(deployed))
                for instr in instrs:
                    print(instr, file=f)
                #print(bytecode.keys())
                #print(bytecode['linkReferences'])
                #print(bytecode['object'])
                #print(bytecode['opcodes'])
                #print(bytecode['sourceMap'])

if __name__ == '__main__':
    config_path = sys.argv[1]
    addr = sys.argv[2]
    main(config_path, addr)
