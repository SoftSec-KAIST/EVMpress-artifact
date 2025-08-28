from semantic_version import Version
import re
import signal
import json
import glob
import subprocess
import queue
import multiprocessing
import threading
import logging
import os
import traceback
#from brownie.project import compiler
import platform

# return a proper path according to the platform.
# the given that must follow the format of the path in Linux.
def get_path(path):
    s = platform.system()
    if s == 'Windows':
        path = path.replace('/mnt/', '')
        drive = path[0]
        drive = drive.upper()
        return drive + ':' + path[1:]
    else:
        return path

'''
from py_mini_racer import MiniRacer
ctx = MiniRacer()
text = open('./bin/wasm/test.js').read()
ctx.eval(text)
'''

# source info directory where source code information from Etherscan is stored.
SOURCE_INFO_DIR = get_path('/data5/evm/source/')
# extracted from the bigquery.
# csv files that contain the runtime bytecode information.
#DEPLOY_INFO_DIR = get_path('/mnt/e/EVM/db/bigquery-to_20230418/')
# directory where the compiled json files are stored.
OUT_DIR = '/data5/evm/compile/' # get_path('/data1/jidoc01/compiled-to_20231231/')
if os.path.exists(OUT_DIR) == False:
    os.makedirs(OUT_DIR, exist_ok=True)
# the path of the verified bytecode list (about 350,000).
#VERIFIED_BC_LIST_PATH = get_path('/home/jidoc01/dedup_list.txt')
# hex only
HEX_DIR = get_path('/data5/evm/bytecode')
# we assume that the current directory is the root (GT).
COMPILER_BIN_DIR = '/home/soomink/evm/ethtyperec-gt/solc-bin/'
# the number of running processes
PROCESSES = 85
# Coming from brownie internal implementation.
# We should feed the input json with proper evmVersion such as paris, etc.
# For compiler binaires, refer to https://solc-bin.ethereum.org/windows-amd64/solc-windows-amd64-v0.4.22+commit.4cb486ee.zip
EVM_SOLC_VERSIONS = [
    ("cancun", Version("0.8.24")),
    ("shanghai", Version("0.8.20")),
    ("paris", Version("0.8.18")),
    ("london", Version("0.8.7")),
    ("berlin", Version("0.8.5")),
    ("istanbul", Version("0.5.14")), # fixed; refer to official solidity release notes
    ("petersburg", Version("0.5.5")),
    ("byzantium", Version("0.4.0")),
]

def read_json(path):
    with open(path, 'r') as f:
        return json.load(f)

def write_json(path, data):
    with open(path, 'wt', encoding='utf-8') as f:
        json.dump(data, f, indent=2)

def combine_input_json_with_info(source_info, input_json, compiler_version, optimizes, runs):
    outputSelection = {
        #'*': [ 'abi', 'evm.deployedBytecode', 'evm.assembly' ],
        '*': ['*'],
        '': ['ast'],
    }
    if 'settings' not in input_json:
        input_json['settings'] = {}
    settings = input_json['settings']
    settings['outputSelection'] = {
        '*': outputSelection
    }
    if 'remappings' not in settings:
        settings['remappings'] = []
    if 'evmVersion' not in settings or settings['evmVersion'].lower() == 'default':
        settings['evmVersion'] = next(i[0] for i in EVM_SOLC_VERSIONS if Version.coerce(compiler_version) >= i[1])
    if 'optimizer' not in settings: # it is because a fake info can exist in the given input json.
        settings['optimizer'] = {
            'enabled': optimizes,
            'runs': runs
        }
    return input_json

import solcx

def generate_input_json(sc, evm_version):
    if sc.startswith('{'): # multiple source files
        # there are two kinds of sources:
        # 1. the source code is a json string
        # 2. the source code is a set of source files
        if sc.startswith('{{'):
            sc = sc[1:-1]
        input_json = json.loads(sc)
        if 'settings' not in input_json:
            input_json = {
                'language': 'Solidity',
                'sources': input_json
            }
    else: # single source file
        input_json = {
            'language': 'Solidity',
            'sources': {
                'main.sol': {
                    'content': sc
                }
            },
            'settings': {
                'evmVersion': evm_version,
            }
        }
    return input_json

def prune_compiler_version(version):
    if version.find('+commit') != -1:
        version = version[:version.find('+commit')]
    if version.find('-') != -1:
        version = version[:version.find('-')]
    version = version[1:]
    return version

def parse_instrumented_compiler_output(msg):
    #print(msg)
    #exit(-1)
    line_no = 0
    lines = msg.split('\n')
    json_str = None
    codegen_irs = {}
    curr_contract_name = None
    while line_no < len(lines):
        line = lines[line_no].strip(); line_no += 1
        if line == "":
            continue
        if line.startswith('{'): # reached json result
            json_str = line
            break
        """
        ======= /home/jidoc01/real-temp/test.sol:ConstantAddresses =======
        --CODEGEN--:5:149
        """
        if line.startswith('======='):
            # the current contract chagned
            i = len('======= ')
            j = line.rfind(' ')
            curr_contract_name = line[i:j]
            continue
        # parse the line with "--CODEGEN--:x:y"
        m = re.match(r'--CODEGEN--:(\d+):(\d+)', line)
        if m != None:
            src = lines[line_no].strip(); line_no += 1
            codegen_ir = src.encode('utf-8').decode('unicode_escape')
            codegen_key = f'{curr_contract_name}:{m.group(1)}:{m.group(2)}'
            codegen_irs[codegen_key] = codegen_ir

    if json_str == None:
        raise Exception("No json result found")

    out_json = json.loads(json_str)
    out_json['codegen'] = codegen_irs

    return out_json

def compile(source_info_dir, addr):
    # TODO: find the source file that crawls the source code from the Etherscan.
    # read source info that contains the source code.
    source_info_path = f'{source_info_dir}/{addr}.json'
    source_info = read_json(source_info_path)

    sc = source_info['SourceCode']

    compiler_version = source_info['CompilerVersion']
    # skip vyper binaries
    # TODO: support vyper?
    if compiler_version.startswith('vyper'):
        raise Exception(f'Unsupported compiler version: {compiler_version}')
    compiler_version = prune_compiler_version(compiler_version)

    optimizes = True if source_info['OptimizationUsed'] == '1' else False
    evm_version = source_info['EVMVersion']

    runs = int(source_info['Runs'])

    input_json = generate_input_json(sc, evm_version)
    input_json = combine_input_json_with_info(source_info, input_json, compiler_version, optimizes, runs)

    # only for testing
    '''
    with open('./temp-in.json', 'wt') as f:
        f.write(json.dumps(input_json, indent=4))
    '''

    INSTRUMENT_MIN = '0.4.11'   # in **our** dataset
    INSTRUMENT_MAX = '0.8.0'    # half-opended interval
                                # check by generated-sources

    # FIXME!
    """
    if Version(compiler_version) != Version('0.5.0'):
        raise Exception('')
        # return
        # continue # FIXME: just for a test
    """

    #print(compiler_version)

    if Version(compiler_version) < Version('0.4.10'):
        # from 0.4.8, the compiler outputs source-level information in the assembly.
        # and, from 0.4.10, the compiler supports the standard-json interface.
        raise Exception(f'Too old compiler version: {compiler_version}')
        '''
    elif Version(compiler_version) == Version('0.4.9'):
        # 0.4.9 does not support the standard-json input interface.
        compiler_path_format = f'{COMPILER_BIN_DIR}/windows/solc-windows-amd64-v{compiler_version}*/solc.exe'
        path_candidates = glob.glob(compiler_path_format)
        assert len(path_candidates) != 0, f'No compiler binary found for version {compiler_version}'
        compiler_path = path_candidates[0]

        args = []
        args.append(compiler_path)
        if optimizes:
            args.append('--optimize')
        args.append('--optimize-runs')
        args.append(str(runs))
        args.append('--combined-json')
        args.append(','.join(['abi', 'asm', 'bin', 'bin-runtime', 'opcodes']))

        p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, err = p.communicate(input=sc.encode('utf-8'))
        p.terminate()

        out_msg = out.decode('utf-8')
        err_msg = err.decode('utf-8')
        if p.returncode != 0:
            raise Exception(f'Failed to compile: {err_msg}')

        output_json = json.loads(out_msg)
        '''
    ### version < 0.8.0
    ### experimental ABI encoder v2 being used!
    ### instrumented compiler is used for compiling the source code.
    elif Version(compiler_version) >= Version(INSTRUMENT_MIN) and Version(compiler_version) < Version(INSTRUMENT_MAX):
        INSTRUMENTED_COMPILER_BIN_DIR = COMPILER_BIN_DIR + 'solc-v' + compiler_version + '/'
        INSTRUMENTED_COMPILER_BIN_PATH = INSTRUMENTED_COMPILER_BIN_DIR + '/solc'
        ld_path = '/data2/evm/solc-bin/ld-linux-x86-64.so.2'
        compiler_path = INSTRUMENTED_COMPILER_BIN_PATH
        my_env = os.environ.copy()
        if Version(compiler_version) >= Version('0.4.11') and Version(compiler_version) <= Version('0.4.15'):
            my_env['LD_LIBRARY_PATH'] = '/data2/evm/solc-bin/:/home/soomink/evm/ethtyperec-gt/libs/libboost/:/home/soomink/evm/ethtyperec-gt/libs/solc-v%s/' % compiler_version
        else:
            my_env['LD_LIBRARY_PATH'] = '/data2/evm/solc-bin'

        # we use --asm to print out the current contract name when extracting the codegen IR.
        # 1. get standard json
        args = [ ld_path, compiler_path, '--standard-json' ]
        p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=my_env)
        out, err = p.communicate(input=json.dumps(input_json).encode('utf-8'))
        p.terminate()
        out_msg = out.decode('utf-8')
        err_msg = err.decode('utf-8')
        if p.returncode != 0:
            raise Exception(f'Failed to compile: {err_msg}')
        out_msg = out_msg.replace('\r\n', '\n') # fak u windows CRLF :)
        #print(out_msg)
        #exit(-1)
        """
        if '--CODEGEN--' in out_msg:
            # 2. for instrumented result
            args = [ compiler_path, '--asm' ] #FIXME: this is tricky :p
            p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out, err = p.communicate(input=json.dumps(input_json).encode('utf-8'))
            p.terminate()
            out_msg = out.decode('utf-8')
            err_msg = err.decode('utf-8')
            if p.returncode != 0:
                raise Exception(f'Failed to compile: {err_msg}')
            out_msg = out_msg.replace('\r\n', '\n') # fak u windows CRLF :)
        """
        output_json = parse_instrumented_compiler_output(out_msg)

        pass
    elif False and Version(compiler_version) < Version('0.4.22'):
        # for version < 0.4.22,
        # we use local compiler binaries instead of brownie library.
        # because brownie supports only versions newer than or equal to 0.4.22.
        compiler_path_format = f'{COMPILER_BIN_DIR}/windows/solc-windows-amd64-v{compiler_version}*/solc.exe'
        path_candidates = glob.glob(compiler_path_format)
        assert len(path_candidates) != 0, f'No compiler binary found for version {compiler_version}'
        compiler_path = path_candidates[0]

        # actually, the standard-json interface is supported from 0.4.11.
        # TODO: before 0.4.11, use the old interface.
        args = [ compiler_path, '--standard-json' ]
        p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=my_env)
        out, err = p.communicate(input=json.dumps(input_json).encode('utf-8'))
        p.terminate()

        out_msg = out.decode('utf-8')
        err_msg = err.decode('utf-8')
        if p.returncode != 0:
            raise Exception(f'Failed to compile: {err_msg}')

        output_json = json.loads(out_msg)
        '''
    elif Version(compiler_version) < Version('0.4.10'):
        # refer to https://github.com/ethereum/solidity/releases/tag/v0.4.8
        # you can download the compiler binaries using tags.
        # for version < 0.4.10,
        # the linux binaries throw errors (e.g. boost library, etc).
        # TODO: handle this case in Windows.
        raise Exception(f'Too old compiler version: {compiler_version}')
    elif Version(compiler_version) < Version('0.4.22'):
        # for version < 0.4.22,
        # we use local compiler binaries instead of brownie library.
        # because brownie supports only versions newer than or equal to 0.4.22.
        compiler_path_format = f'{COMPILER_BIN_DIR}/solc-linux-amd64-v{compiler_version}*'
        path_candidates = glob.glob(compiler_path_format)
        assert len(path_candidates) != 0, f'No compiler binary found for version {compiler_version}'
        compiler_path = path_candidates[0]

        args = [ compiler_path, '--standard-json' ]
        p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, err = p.communicate(input=json.dumps(input_json).encode('utf-8'))
        p.terminate()

        out_msg = out.decode('utf-8')
        err_msg = err.decode('utf-8')
        if p.returncode != 0:
            raise Exception(f'Failed to compile: {err_msg}')

        output_json = json.loads(out_msg)
        '''
    else:
        # versions newer than or equal to 0.4.22
        # compiler.set_solc_version(compiler_version)
        # output_json = compiler.compile_from_input_json(input_json)
        solcx_dir = solcx.get_solcx_install_folder()
        solc_path = f'{solcx_dir}/solc-v{compiler_version}'
        if not os.path.exists(solc_path):
            solcx.install_solc(f'v{compiler_version}')
        #with open('temp_input_json.json', 'wt') as f:
        #    f.write(json.dumps(input_json, indent=4))
        #exit(-1)
        output_json = solcx.compile_standard(input_json, solc_binary=solc_path)

    return output_json

def read_text(path):
    with open(path, 'r') as f:
        return f.read()

# extract the auxdata in the compiled runtime code.
# returns auxdata bytes.
# if not found, returns None.
def get_auxdata_info(asm):
    lines = asm.split('\n')
    for line in lines:
        line = line.strip()
        PREFIX = 'auxdata: 0x'
        i = line.find(PREFIX)
        if i == -1:
            continue
        i += len(PREFIX)
        data = line[i:]
        return data
    return None

def find_runtime_bytecode_info(output_json, addr, addr_to_bc_map):
    # now, we check if the output runtime code is equivalent to the one
    # in the on-chain network.
    #print(output_json)
    #print(output_json)
    contracts = output_json['contracts']

    # this is the ground-truth (runtime) bytecode
    # onchain_bc = addr_to_bc_map[addr]
    onchain_bc = read_text(f'{HEX_DIR}/{addr}.json')
    if onchain_bc.startswith('0x'):
        # remove 0x prefix
        onchain_bc = onchain_bc[2:]

    found = None

    #print('onchain:')
    #print(onchain_bc)

    # there are multiple contract files, and each file contains multiple contracts.
    # we should find the contract that has the same runtime bytecode.
    for contract_file_name in contracts:
        if found is not None: break
        contract_file = contracts[contract_file_name]
        for contract_name in contract_file:
            contract = contract_file[contract_name]
            abi = contract['abi']
            evm = contract['evm']
            if 'deployedBytecode' not in evm:
                continue
            if 'object' not in evm['deployedBytecode']:
                continue
            deployed_bc = evm['deployedBytecode']['object']
            if deployed_bc == '': continue
            asm = evm['assembly']
            # filter out the runtime code suffices such as hash values
            def filter_bc(bc):
                """
                # TODO: gather more hash patterns?
                '''
0xa1
0x65 'b' 'z' 'z' 'r' '0'
0x58 0x20 <32 bytes swarm hash>
0x00 0x29
                '''
                i = bc.find('a165627a7a72305820')
                # a2 ; 65 62 7a 7a 72 31; 58 2X
                if i != - 1:
                    bc = bc[:i]
                '''
0xa2
0x64 'i' 'p' 'f' 's'
0x58 0x22 <34 bytes IPFS hash>
0x64 's' 'o' 'l' 'c'
0x43 <3 byte version encoding>
0x00 0x33
                '''
                i = bc.find('a264697066735822')
                if i != -1:
                    bc = bc[:i]
                """

                "aX 65 XX XX XX XX XX 58 2X"
                import re
                patterns = [
                    r'a[1-2]64[0-9a-f]{8}582[0-9]',
                    r'a[1-2]65[0-9a-f]{10}582[0-9]',
                ]
                for pattern in patterns:
                    res = re.findall(pattern, bc)
                    if len(res) == 0:
                        continue
                    m = res[-1]
                    # m is a Match
                    # now, we want to remove the suffixes.
                    i = bc.find(m)
                    bc = bc[:i]
                    return bc
                return bc
            '''
            maybe_auxdata = get_auxdata_info(asm)
            if maybe_auxdata is not None:
                # if there was an auxdata, we should remove it from the runtime code.
                i = deployed_bc.find(maybe_auxdata)
                if i == -1:
                    raise Exception(f'auxdata exists but not found in the runtime code: {addr}')
                filtered_deployed_bc = deployed_bc[:i]
                filtered_onchain_bc = onchain_bc[:i]
            else:
                filtered_deployed_bc = deployed_bc
                filtered_onchain_bc = onchain_bc
            '''
            filtered_deployed_bc = filter_bc(deployed_bc)
            filtered_onchain_bc = filter_bc(onchain_bc)
            # if there are immutable references, we should filter them out.
            # since only on-chain bytecode includes the immutable references.
            if 'immutableReferences' in evm['deployedBytecode']:
                immutRefs = evm['deployedBytecode']['immutableReferences']
                placeholderInfos = []
                for k in immutRefs:
                    l = immutRefs[k]
                    for e in l:
                        token_len = e['length'] * 2
                        token_start = e['start'] * 2
                        placeholderInfos.append((token_start, token_len))
                # filter out if the original (on-chain) bytecodes does not include
                # the placeholder positions.
                does_skip = False
                for (token_start, token_len) in placeholderInfos:
                    if token_start >= len(filtered_onchain_bc) or token_start + token_len >= len(filtered_onchain_bc):
                        does_skip = True
                if does_skip: continue
                for (token_start, token_len) in placeholderInfos:
                    def replace_from_to(s, start, end, new):
                        return s[:start] + new + s[end:]
                    filtered_deployed_bc = replace_from_to(filtered_deployed_bc, token_start, token_start+token_len, '0' * token_len)
                    filtered_onchain_bc = replace_from_to(filtered_onchain_bc, token_start, token_start+token_len, '0' * token_len)
            """
            print('deployed:')
            print(deployed_bc)
            print('onchain_bc')
            print(onchain_bc)
            """
            if filtered_deployed_bc.startswith(filtered_onchain_bc):
                found = {
                    'addr': addr,
                    'contractFile': contract_file_name,
                    'contract': contract_name,
                    'abi': abi,
                    'asm': asm,
                    'opcodes': evm['deployedBytecode']['opcodes'],
                    'bytecode': deployed_bc
                }
                break

    # just for testing
    does_test = False
    def gen_detail():
        if not does_test:
            return ""
        with open('./temp-out-3.json', 'wt') as f:
            f.write(json.dumps(output_json, indent=4))
            #f.write(asm)
        return ""

    assert found is not None, f'Runtime bytecode not found for {addr}' + gen_detail()

    return found

addr_to_bc_map = {}

logger_info = logging.getLogger('info')
logger_err = logging.getLogger('err')
logger_warn = logging.getLogger('warn')
logger_info.addHandler(logging.FileHandler('info.log', encoding='utf-8'))
logger_err.addHandler(logging.FileHandler('err.log', encoding='utf-8'))
logger_warn.addHandler(logging.FileHandler('warn.log', encoding='utf-8'))

err_f = open('err.txt', 'w')

def info(msg): logger_info.error(msg)
#def error(msg): logger_err.error(msg)
def error(msg):
    err_f.write('%s\n' % msg)
    err_f.flush()
def warn(msg): logger_warn.error(msg)

if os.path.exists('info.log'):
    os.remove('info.log')
if os.path.exists('err.log'):
    os.remove('err.log')
if os.path.exists('warn.log'):
    os.remove('warn.log')

def extract_and_write_info(addr):
    # raw json file that solidity compiler would emit
    output_json = compile(SOURCE_INFO_DIR, addr)
    # informative json file that contains the low-level information of the mainnet bc
    #compile_info_json = find_runtime_bytecode_info(output_json, addr, addr_to_bc_map)

    #compile_info_path = f'{OUT_DIR}/{addr}.json'
    raw_compile_info_path = f'{OUT_DIR}/{addr}-out.json'
    #write_json(compile_info_path, compile_info_json)
    write_json(raw_compile_info_path, output_json)

# just for testing
#extract_and_write_info('0xdd4d4ba0d626ba02a3a66eb227f97e4271efb4ee')
#exit(0)

def action(in_queue, out_queue):
    local_map = {}
    while True:
        try:
            path = in_queue.get_nowait()
            print(f'path: {path}')
        except:
            break
        with open(path, 'r') as f:
            lines = f.readlines()
            for line in lines:
                line = line.strip()
                if line == '': continue
                addr, timestamp, bc = line.strip().split(',')
                if not addr.startswith('0x'):
                    continue
                local_map[addr] = bc
    out_queue.put(local_map)

"""
def construct_addr_to_bc_map(info_dir):
    global addr_to_bc_map
    addr_to_bc_map.clear()

    pathes = glob.glob(f'{info_dir}/*')
    in_queue = queue.Queue()
    for path in pathes:
        in_queue.put(path)

    out_queue = queue.Queue()
    procs = [ threading.Thread(target=action, args=(in_queue, out_queue,)) for _ in range(PROCESSES) ]
    for proc in procs:
        proc.start()
    for proc in procs:
        proc.join()

    while not out_queue.empty():
        local_map = out_queue.get()
        addr_to_bc_map.update(local_map)
    info(f'addr_to_bc_map: {len(addr_to_bc_map)}')
"""

def worker(addr):
    """
    if os.path.exists(f'{OUT_DIR}/{addr}.json'):
        info(f'{addr}: skipped')
        return
    """
    do_worker(addr)
    #info(f'[{addr} done')

uses_try = True

def do_worker(addr):
    if uses_try:
        try:
            extract_and_write_info(addr)
            info(f'{addr}: done')
            print(f'{addr}: done')
        except Exception as e:
            err_kind = str(e).replace('\n', ' ')
            trace = traceback.format_exc().replace('\n', ' ')
            err_msg = f'{addr}: error => {err_kind} ({trace})'
            error(err_msg)
            print(err_msg)
    else:
        extract_and_write_info(addr)
        info(f'{addr}: done')

debug = False

def test():
    addr = '0xf14521b32342b518164587eaac64af22fdf08ae0'
    do_worker(addr)
    print('ok')
    exit(0)

if debug:
    test()
    exit(0)

def install_solcx_all():
    versions = solcx.get_installable_solc_versions()
    in_queue = queue.Queue()
    for version in versions:
        in_queue.put(version)
    def action(in_queue):
        while True:
            try:
                version = in_queue.get_nowait()
            except:
                break
            while True:
                try:
                    solcx.install_solc(version)
                    break
                except:
                    continue # re-try
    procs = [ threading.Thread(target=action, args=(in_queue,)) for _ in range(1) ]
    for proc in procs:
        proc.start()
    for proc in procs:
        proc.join()
    print('solcx installed')

def init():
    signal.signal(signal.SIGINT, sig_handler)

    install_solcx_all()

    #test = compile(SOURCE_INFO_DIR, '0x00000000000fe8503db73c68f1a1874eb9d86883')
    #print(test)
    #exit(0)

    #construct_addr_to_bc_map(DEPLOY_INFO_DIR)
    os.makedirs(OUT_DIR, exist_ok=True)

# return the list of verified contracts through Etherscan.
def get_worklist():
    pathes = glob.glob(f'{SOURCE_INFO_DIR}/*.json')
    ret = []

    """
    l = open('/home/jidoc01/gt/dedup_list.txt', 'r').read().split('\n')
    for addr in l:
        addr = addr.strip()
        if addr == '':
            continue
        tokens = addr.split(' ')
        addr = tokens[0]
        ret.append(addr)
    """

    for path in pathes:
        basename = os.path.basename(path)
        name, ext = os.path.splitext(basename)
        ret.append(name)
    return ret

def get_worklist_from_list(list_path):
    ret = []

    l = open(list_path, 'r').read().split('\n')
    for addr in l:
        addr = addr.strip()
        if addr == '':
            continue
        addr = addr.split(': ')[1]
        if addr.startswith('0x') == False:
            continue
        ret.append(addr)
        #compile_path = '/data5/evm/compile/%s-out.json' % addr
        #if not os.path.exists(compile_path) or os.path.getsize(compile_path) == 0:
        #    ret.append(addr)
    return ret

def sig_handler(signum, frame):
    print('Received signal', signum)
    exit(0)

def run():
    init()
    #test()

    #worklist = get_worklist()

    #FIXME
    worklist = get_worklist_from_list('./data/addr_before_2025.txt')

    """
    in_queue = queue.Queue()
    for addr in worklist:
        in_queue.put(addr)
    """

    uses_multi_proc = True
    #worklist= worklist[:1]
    import time
    start_time = time.time()
    if uses_multi_proc:
        pool = multiprocessing.Pool(PROCESSES)
        pool.map(worker, worklist)
    else:
        for addr in worklist:
            worker(addr)
    end_time = time.time()
    print(f'Done!')
    print(f'Elapsed time: {end_time - start_time} sec')

    """
    procs = [ threading.Thread(target=worker, args=(i, in_queue, )) for i in range(PROCESSES) ]
    for proc in procs:
        proc.start()
    import time
    for proc in procs:
        while proc.is_alive():
            time.sleep(1) # for the signal handler to work
    """

if __name__ == '__main__':
    run()
