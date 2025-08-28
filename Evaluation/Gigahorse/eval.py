import glob
import os
import json
import multiprocessing
import time

# HighLevelFunctionName
# pub arg의 경우 -> 그냥 type이 일치하는지와 동치임 -> 여기서 확인안함

#RES_DIR = '/data6/jidoc01/gigahorse/250310/'
HEX_DIR = '/data5/evm/bytecode_final/'
RES_DIR = '/data5/jidoc01/gigahorse/sub24-disable_inline-T120/'
RES_DIR = '/data5/jidoc01/gigahorse/250613-no_multiple/'
RES_DIR2 = '/data5/jidoc01/gigahorse/sub24-disable_inline-T120/'
FUNC_GT_DIR = '/data5/evm/gt_func_final_yul_codegen/'
SIG_DB_PATH = '/home/jidoc01/gigahorse-toolchain/PublicFunctionSignature.facts'

def read_public_function(file_path, func_info):
    with open(file_path, 'rt') as f:
        for line in f.readlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            tokens = line.split('\t')
            # addr / sha3
            if len(tokens) < 2:
                continue
            addr = tokens[0]
            if addr == '0x0':
                continue
            sha3 = tokens[1]
            func_info[addr] = {
                'sha3': sha3,
                'kind': 'pub'
            }

def read_priv_function(file_path, func_info, hex_len):
    with open(file_path, 'rt') as f:
        for line in f.readlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            tokens = line.split('\t')
            # addr / arg_cnt / ret_cnt
            if len(tokens) < 3:
                continue
            addr = tokens[0] # hex
            if addr in func_info: # already exists as public function
                # maybe it is a public function
                continue
            if int(addr, 16) >= hex_len: # addr is out of range
                continue
            arg_cnt = int(tokens[1])
            ret_cnt = int(tokens[2])
            func_info[addr] = {
                'arg_cnt': arg_cnt,
                'ret_cnt': ret_cnt,
                'kind': 'priv'
            }


def worker(arg):
    #dir_path, sigs = arg
    dir_path = arg
    addr = os.path.basename(dir_path)
    res = {
        'addr': addr,
        'data': {
            'fp_list': [],
        },
    }

    gt_path = os.path.join(FUNC_GT_DIR, f'{addr}.json')
    if not os.path.exists(gt_path):
        raise Exception(f'GT file not found for {addr}')
    gt_json = json.load(open(gt_path, 'rt'))

    output_func_info = {}

    hex_path = os.path.join(dir_path, 'out', 'bytecode.hex')
    if not os.path.exists(hex_path):
        res['error'] = 'bytecode.hex not found'
        return res
    with open(hex_path, 'rt') as f:
        hex_len = len(f.read().strip()) // 2

    # output: public function
    output_pub_func_info_path = os.path.join(dir_path, 'out', 'PublicFunction.csv')
    if not os.path.exists(output_pub_func_info_path):
        # maybe error in decompilation
        res['error'] = 'PublicFunction.csv not found'
        return res
    read_public_function(output_pub_func_info_path, output_func_info)

    # output: private function
    output_func_info_path = os.path.join(dir_path, 'out', 'FunctionInfo.csv')
    if not os.path.exists(output_func_info_path):
        # maybe error in decompilation
        res['error'] = 'FunctionInfo.csv not found'
        return res
    read_priv_function(output_func_info_path, output_func_info, hex_len)

    # for testing
    output_func_info2 = {}
    try:
        read_public_function(os.path.join(RES_DIR2, addr, 'out', 'PublicFunction.csv'), output_func_info2)
        read_priv_function(os.path.join(RES_DIR2, addr, 'out', 'FunctionInfo.csv'), output_func_info2, hex_len)
    except Exception as e:
        return {'error': str(e)}

    def get_gt_kind_from_label(label):
        if 'visibility' not in label: # yul func
            return 'priv'
        if label['visibility'] == 'public' or label['visibility'] == 'external':
            return 'pub'
        else:
            return 'priv'

    def inc(func_kind, eval_kind, a):
        if func_kind not in res:
            res[func_kind] = {}
        if eval_kind not in res[func_kind]:
            res[func_kind][eval_kind] = {}
        if a not in res[func_kind][eval_kind]:
            res[func_kind][eval_kind][a] = 0
        res[func_kind][eval_kind][a] += 1

    # 1. gt-aspect
    for addr in gt_json: # gt uses decimal addresses
        kind = get_gt_kind_from_label(gt_json[addr])
        label = gt_json[addr]
        addr = int(addr, 10)
        addr = hex(addr)  # convert to hex for consistency with output
        if addr not in output_func_info: # fn
            if addr not in output_func_info2:
                print(res['addr'], 'fn', kind, addr)
            inc('func', kind, 'fn')
        else:
            pred = output_func_info[addr]
            if pred['kind'] != kind: # fp
                #if addr not in output_func_info2:
                #    print(res['addr'], 'fp', kind, addr)
                inc('func', kind, 'fp')
            else:
                inc('func', kind, 'tp')
                if kind == 'priv':
                    # check arg/ret count
                    gt_arg_cnt = len(label['params'])
                    gt_ret_cnt = len(label['returnType'])
                    output_arg_cnt = output_func_info[addr]['arg_cnt']
                    output_ret_cnt = output_func_info[addr]['ret_cnt']
                    if gt_arg_cnt != output_arg_cnt:
                        inc('var-arg', kind, 'fp')
                    else:
                        inc('var-arg', kind, 'tp')
                    if gt_ret_cnt != output_ret_cnt:
                        inc('var-ret', kind, 'fp')
                    else:
                        inc('var-ret', kind, 'tp')
                else:
                    # public function does not have arg/ret count in output
                    hash = output_func_info[addr]['sha3']
                    if 'hashes' not in res['data']:
                        res['data']['hashes'] = []
                    res['data']['hashes'].append(hash)
                    """
                    if hash in sigs:
                        inc('var-arg', kind, 'tp')
                    else:
                        inc('var-arg', kind, 'fp')
                    """

    # 2. output-aspect
    for addr in output_func_info:
        kind = output_func_info[addr]['kind']
        addr_dec = int(addr, 16)
        addr_dec = str(addr_dec)
        if addr_dec not in gt_json: # fp
            if addr not in output_func_info2: # unique fp
                print(res['addr'], 'fp', kind, addr)
            inc('func', kind, 'fp')
        else:
            pass

    return res

def main():
    start_time = time.time()
    pool = multiprocessing.Pool(processes=80)

    res = {
        'func': {
            'pub': {
                'tp': 0,
                'fp': 0,
                'fn': 0,
            },
            'priv': {
                'tp': 0,
                'fp': 0,
                'fn': 0,
            },
        },
        'var-arg': {
            'pub': {
                'tp': 0,
                'fp': 0,
                'fn': 0,
            },
            'priv': {
                'tp': 0,
                'fp': 0,
                'fn': 0,
            },
        },
        'var-ret': {
            'pub': {
                'tp': 0,
                'fp': 0,
                'fn': 0,
            },
            'priv': {
                'tp': 0,
                'fp': 0,
                'fn': 0,
            },
        },
    }
    with open(SIG_DB_PATH, 'rt') as f:
        sigs = {}
        sig_db = f.readlines()
        for line in sig_db:
            line = line.strip()
            tokens = line.split('\t')
            if len(tokens) < 2:
                continue
            hash = tokens[0]
            sig = tokens[1]
            sigs[hash] = sig

    res_files = glob.glob(f'{RES_DIR}/*')
    res_files = [f for f in res_files if os.path.isdir(f)] #directories only
    #res_files = res_files[:100]
    #args = [ (path, sigs) for path in res_files ]

    addrs = [os.path.basename(f) for f in res_files]
    per_addr_len = {}
    for addr in addrs:
        hex_path = HEX_DIR + addr + '.hex'
        with open(hex_path, 'rb') as f:
            f.seek(0, 2)
            hex_len = f.tell() // 2 # 2 bytes per hex char
        per_addr_len[addr] = hex_len
    addrs = sorted(addrs, key=lambda x: per_addr_len[x], reverse=True)
    addrs = addrs[:10000] # top 10000 by length
    res_files = [os.path.join(RES_DIR, addr) for addr in addrs]

    for curr_res in pool.imap_unordered(worker, res_files):
        if curr_res == None: # skip errors
            continue
        if 'error' in curr_res:
            continue
        for category in curr_res:
            if category == 'addr':
                continue
            if category == 'data': # pub arg (hash)
                # 오버헤드 때문에 main에서 dict 조회
                if 'hashes' not in curr_res['data']:
                    continue
                for hash in curr_res['data']['hashes']:
                    if hash in sigs:
                        res['var-arg']['pub']['tp'] += 1
                    else:
                        print(curr_res['addr'], 'var-arg pub fp', hash)
                        res['var-arg']['pub']['fp'] += 1
                continue
            for kind in curr_res[category]:
                for s in curr_res[category][kind]:
                    res[category][kind][s] += curr_res[category][kind].get(s, 0)

    # f1 계산
    for category in res:
        if category == 'addr' or category == 'data':
            continue
        for kind in res[category]:
            tp = res[category][kind].get('tp', 0)
            fp = res[category][kind].get('fp', 0)
            fn = res[category][kind].get('fn', 0)
            total = tp + fp + fn
            if total > 0:
                precision = tp / (tp + fp) if (tp + fp) > 0 else 0
                recall = tp / (tp + fn) if (tp + fn) > 0 else 0
                f1_score = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            else:
                precision, recall, f1_score = 0, 0, 0

            res[category][kind]['precision'] = precision
            res[category][kind]['recall'] = recall
            res[category][kind]['f1_score'] = f1_score

    with open('./results.json', 'wt') as f:
        json.dump(res, f, indent=4)

    end_time = time.time()
    print(f'Total time taken: {end_time - start_time} seconds')

if __name__ == '__main__':
    main()
