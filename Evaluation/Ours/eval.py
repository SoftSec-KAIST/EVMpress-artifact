import json
import os
import multiprocessing
from common import *

#compiled_dir='D:/db/compiled-to_20231231/'
hex_dir = HEX_DIR
#hex_dir = '/data5/evm/bytecode_deepinfer_fixed/'
out_dir = RES_DIR
#out_dir = '/data5/jidoc01/ours/deepinfer/'
#out_dir = '/data5/jidoc01/ours/250602-no_inc/'
func_gt_dir = GT_DIR
#func_gt_dir = '/data5/evm/gt_func_deepinfer/'
stor_gt_dir = GT_STOR_DIR

#filter CODEGEN
"""
def filter_out_codegen(addrs):
    new_addrs=[]
    for addr in addrs:
        compiled_path = compiled_dir + addr + '.json'
        if os.path.exists(compiled_path) == False:
            continue
        txt = open(compiled_path).read()
        if 'CODEGEN' in txt:
            continue
        new_addrs.append(addr)
    return new_addrs
print('len before filter', len(addrs))
addrs=filter_out_codegen(addrs)
print('curr len', len(addrs))
with open('./working-addrs.txt', 'wt') as f:
    for addr in addrs:
        f.write(addr + '\n')
"""

import json

def init_worker():
    if brave_mode:
        return
    wid = multiprocessing.current_process()._identity[0] # 1, 2, ...
    idx = wid - 1
    half = multiprocessing.cpu_count() // 2
    idx_map = [ 42, 43, 42 + half, 43 + half ] # FIXME
    os.sched_setaffinity(0, [ idx_map[idx] ])

def make_init_fields():
    res = {}
    res['tp'] = []
    res['fp'] = []
    res['fn'] = []
    return res

def inc_field(m, name, info):
    if name not in m:
        m[name] = []
    m[name].append(info)

def get_gt_kind_from_label(label):
    if 'visibility' not in label: # yul func
        return 'priv'
    if label['visibility'] == 'public' or label['visibility'] == 'external':
        return 'pub'
    else:
        return 'priv'

def convert_to_gt_str(l):
    def _convert_to_str(info):
        kind = info['kind']
        if kind == 'primitive':
            ty = info['type']
            return ty
        if kind == 'enum':
            return 'uint8'
        if kind == 'array':
            baseTy = _convert_to_str(info['base'])
            length = info['length']
            suffix = '[]' if length == 0 else f'[{length}]'
            return baseTy + suffix
        if kind == 'struct':
            members = info['members']
            members = map(lambda x: _convert_to_str(x), members)
            return '(' + ', '.join(members) + ')'
        if kind == 'mapping':
            keyTy = _convert_to_str(info['key'])
            valueTy = _convert_to_str(info['value'])
            return f'mapping ({keyTy} => {valueTy})'
        if kind == 'function':
            return 'address'
        raise Exception('unknown kind: ' + kind)
    ret = []
    for info in l:
        ret.append(_convert_to_str(info))
    return ret

# normalize type string for comparison.
# e.g. string => bytes
def normalize_type_str(s):
    s = s.replace('string', 'bytes')
    s = s.replace('contract', 'address')
    s = s.replace('bytes32', 'uint256')
    s = s.replace('uint256', 'uint') # 긴 걸 짧게
    s = s.replace('int256', 'uint') # 구분불가
    s = s.replace('address', 'uint160') # 구분불가
    return s

def worker_for_func(contract_addr, out, res):
    # parse gt for func
    gt_path = func_gt_dir + contract_addr + '.json'
    if not os.path.exists(gt_path):
        print(f'[-] GT file not found for {contract_addr}: {gt_path}')
        return
    with open(gt_path) as f:
        gt = json.load(f)
        labels = {}
        for key, value in gt.items():
            addr = int(key)
            hex_key = hex(addr)
            labels[hex_key] = value # use an integer key
    # parse gt for storage
    stor_gt_path = stor_gt_dir + contract_addr + '.json'
    if os.path.exists(stor_gt_path):
        with open(stor_gt_path) as f:
            stor_gt = json.load(f)
            stor_labels = {}
            for n in stor_gt:
                name = n['name']
                #slot = hex(int(n['slot']))
                #off = hex(n['offset'])
                slot = n['slot']
                off = n['offset']
                ty = n # itself
                stor_key = (slot, off)
                stor_labels[stor_key] = ty
        stor_gt_exists = True
    else:
        stor_gt_exists = False

    # parse model output
    # function predictions
    func_preds = {}
    """
    for n in out['PubFuncs']:
        func_preds[n['Addr']] = 'pub'
    for n in out['PrivFuncs']:
        func_preds[n['Addr']] = 'priv'
    """
    for addr_hex_str in out['Funcs']:
        func_kind = out['Funcs'][addr_hex_str]
        if func_kind not in ['pub', 'priv']:
            continue
        addr_int = int(addr_hex_str, 16)
        func_preds[addr_hex_str] = func_kind

    # type predictions
    type_preds = {} # for functions, either pub or priv
    stor_preds = {} # for storage variables
    for n in out['Types']:
        kind = n['Kind']
        if kind == 'stor': #TODO
            slot = n['Addr']
            off = n['Offset']
            ty = n['Params'][0]
            stor_key = (slot, off)
            stor_preds[stor_key] = ty
        else:
            off = n['Addr']
            params = n['Params']
            rets = n['Returns']
            off_hex_str = hex(off)
            type_preds[off_hex_str] = (params, rets, kind)

    # 1. model perspective
    # functions
    for off in func_preds:
        kind = func_preds[off]
        if off in labels:
            label = labels[off]
            gt_kind = get_gt_kind_from_label(label)
            if 'funcName' not in label:
                raise Exception('[-] no funcName in label:', contract_addr, label)
            gt_name = label['funcName']
            if gt_kind == kind: #tp
                inc_field(res['func'][kind], 'tp', None)
            else: #fp
                details = (gt_kind, gt_name, off)
                inc_field(res['func'][kind], 'fp', details)
        else: #fp
            details = (kind, off)
            inc_field(res['func'][kind], 'fp', details)
    # types-functions
    for off in type_preds:
        pred = type_preds[off]
        kind = pred[2]
        if off in labels:
            label = labels[off]
            gt_kind = get_gt_kind_from_label(label)
            if 'params' not in label:
                raise Exception('[-] no params in label:', contract_addr, label)
            gt_params = label['params']
            gt_ret = label['returnType']
            gt_name = label['funcName']
            if gt_kind == kind:
                #inc_field(res['func'][kind], 'tp', None)
                is_storage = 'isStorage' in label and label['isStorage']
                pred_params = pred[0]
                pred_ret = pred[1]
                def compare(gt, pred):
                    if len(gt) != len(pred):
                        return False
                    for i in range(len(gt)):
                        gt_str = normalize_type_str(gt[i])
                        pred_str = normalize_type_str(pred[i])
                        if gt_str != pred_str:
                            return False
                    return True

                if is_storage == True: # storage 변수는 특별하게 처리함
                    """
                    ex) mapping(address => uint256)
                    => address; uint256
                    ex) T[]
                    => uint256; T
                    """
                    ret_elem = gt_ret[0]
                    if ret_elem['kind'] == 'mapping':
                        gt_params = convert_to_gt_str([ ret_elem['key'] ])
                        gt_ret = convert_to_gt_str([ ret_elem['value'] ])
                    elif ret_elem['kind'] == 'array':
                        gt_params = [ 'uint' ]
                        gt_ret = convert_to_gt_str([ ret_elem['base'] ])
                    else: # FIXME: is this correct?
                        gt_params = []
                        gt_ret = convert_to_gt_str([ ret_elem ])
                    # var
                    if len(gt_params) == len(pred_params):
                        inc_field(res['var'][kind]['arg'], 'tp', None)
                    else:
                        details = (gt_kind, gt_name, off, len(gt_params), len(pred_params))
                        inc_field(res['var'][kind]['arg'], 'fp', details)
                    if len(gt_ret) == len(pred_ret):
                        inc_field(res['var'][kind]['ret'], 'tp', None)
                    else:
                        details = (gt_kind, gt_name, off, len(gt_ret), len(pred_ret))
                        inc_field(res['var'][kind]['ret'], 'fp', details)
                    # type
                    if compare(gt_params, pred_params):
                        inc_field(res['type'][kind]['arg'], 'tp', None)
                    else:
                        details = (gt_kind, gt_name, off, gt_params, pred_params)
                        inc_field(res['type'][kind]['arg'], 'fp', details)
                    if compare(gt_ret, pred_ret):
                        inc_field(res['type'][kind]['ret'], 'tp', None)
                    else:
                        details = (gt_kind, gt_name, off, gt_ret, pred_ret)
                        inc_field(res['type'][kind]['ret'], 'fp', details)
                else: # 일반적인 경우
                    if label['isYul'] == True: # yul 함수라면 -> 타입 확인 않고, 개수만 확인
                        gt_param_num = len(gt_params)
                        gt_ret_num = len(gt_ret)
                        pred_param_num = len(pred_params)
                        pred_ret_num = len(pred_ret)
                        if gt_param_num == pred_param_num:
                            inc_field(res['type'][kind]['arg'], 'tp', None)
                            inc_field(res['var'][kind]['ret'], 'tp', None)
                        else:
                            details = (gt_kind, gt_name, off, gt_param_num, pred_param_num)
                            inc_field(res['type'][kind]['arg'], 'fp', details)
                            inc_field(res['var'][kind]['ret'], 'fp', details)
                        if gt_ret_num == pred_ret_num:
                            inc_field(res['type'][kind]['ret'], 'tp', None)
                            inc_field(res['var'][kind]['ret'], 'tp', None)
                        else:
                            details = (gt_kind, gt_name, off, gt_ret_num, pred_ret_num)
                            inc_field(res['type'][kind]['ret'], 'fp', details)
                            inc_field(res['var'][kind]['ret'], 'fp', details)
                    else:
                        gt_params = convert_to_gt_str(gt_params)
                        gt_ret = convert_to_gt_str(gt_ret)
                        if len(gt_params) == len(pred_params):
                            inc_field(res['var'][kind]['arg'], 'tp', None)
                        else:
                            details = (gt_kind, gt_name, off, len(gt_params), len(pred_params))
                            inc_field(res['var'][kind]['arg'], 'fp', details)
                        if len(gt_ret) == len(pred_ret):
                            inc_field(res['var'][kind]['ret'], 'tp', None)
                        else:
                            details = (gt_kind, gt_name, off, len(gt_ret), len(pred_ret))
                            inc_field(res['var'][kind]['ret'], 'fp', details)
                        if compare(gt_params, pred_params):
                            inc_field(res['type'][kind]['arg'], 'tp', None)
                        else:
                            details = (gt_kind, gt_name, off, gt_params, pred_params)
                            inc_field(res['type'][kind]['arg'], 'fp', details)
                        if compare(gt_ret, pred_ret):
                            inc_field(res['type'][kind]['ret'], 'tp', None)
                        else:
                            details = (gt_kind, gt_name, off, gt_ret, pred_ret)
                            inc_field(res['type'][kind]['ret'], 'fp', details)
            else: # fp
                #details = (kind, off)
                #inc_field(res['func'][kind], 'fp', details)
                pass
        else: # fp
            #details = (kind, off)
            #inc_field(res['func'][kind], 'fp', details)
            pass
    # types-storage
    if stor_gt_exists == True:
        for stor_key in stor_preds:
            if stor_key not in stor_labels: # fp
                inc_field(res['type']['stor']['var'], 'fp', None)
            else:
                inc_field(res['type']['stor']['var'], 'tp', stor_key)
                gt_ty = stor_labels[stor_key]
                pred_ty = stor_preds[stor_key]
                gt_ty_str = normalize_type_str(convert_to_gt_str([ gt_ty ])[0])
                pred_ty_str = normalize_type_str(pred_ty)
                if gt_ty_str == pred_ty_str: # tp
                    inc_field(res['type']['stor']['type'], 'tp', gt_ty)
                else: # fp
                    details = (stor_key, gt_ty_str, pred_ty_str)
                    inc_field(res['type']['stor']['type'], 'fp', details)

        # 2. ground truth perspective
        # functions
        for off in labels:
            if off in func_preds: # tp
                pass
            else: # fn
                label = labels[off]
                gt_kind = get_gt_kind_from_label(label)
                #if label['isYul'] == True: # yul 함수
                #    continue
                details = (gt_kind, label['funcName'], off)
                inc_field(res['func'][gt_kind], 'fn', details)
        # storages
        for stor_key in stor_labels:
            if stor_key in stor_preds: # tp
                pass
            else: # fn
                gt_ty = stor_labels[stor_key]
                gt_ty_str = normalize_type_str(convert_to_gt_str([gt_ty])[0])
                details = (stor_key, gt_ty_str)
                inc_field(res['type']['stor']['var'], 'fn', details)

def worker_for_storage(addr, out, res):
    pass

def worker(addr):
    print('[*] processing', addr)
    res = {}
    res['addr'] = addr

    res_path = out_dir + addr + '.json'
    hex_path = hex_dir + addr + '.hex'
    #if os.path.exists(hex_path) == False:
    #    continue
    if os.path.exists(res_path) == False: # FIXME: check this
        return None

    hex_data = open(hex_path, 'rb').read()
    hex_len = len(hex_data) // 2
    with open(res_path) as f:
        j = json.load(f)
    res['len'] = hex_len

    if 'Error' in j and j['Error'] != '':
        err = j['Error']
        res['err'] = err
        return res
    else:
        res['time_cfg_only']= j['TimeForCFG']
        res['time_gap_only']= j['TimeForGap']
        res['time'] = j['TimeForCFG'] + j['TimeForGap']
        res['time_type'] = j['TimeForType']

    res['func'] = {
        'pub': make_init_fields(),
        'priv': make_init_fields(),
    }
    res['var'] = {
        'pub': {
            'arg': make_init_fields(),
            'ret': make_init_fields(),
        },
        'priv': {
            'arg': make_init_fields(),
            'ret': make_init_fields(),
        }
    }
    res['type'] = {
        'pub': {
            'arg': make_init_fields(),
            'ret': make_init_fields(),
        },
        'priv': {
            'arg': make_init_fields(),
            'ret': make_init_fields(),
        },
        'stor': {
            'var': make_init_fields(),
            'type': make_init_fields(),
        }
    }
    worker_for_func(addr, j, res)
    worker_for_storage(addr, j, res)
    return res

def worker_safe(addr):
    try:
        return worker(addr)
    except Exception as e:
        print(f'[-] Error processing {addr}: {e}')
        raise e

def dump_errors(per_error_addr, per_contract_res):
    with open('./result/error.txt', 'wt') as f:
        # sort by contract count
        errors = sorted(per_error_addr.keys(), key=lambda x: len(per_error_addr[x]), reverse=True)
        for error_kind in errors:
            f.write('* error_kind: ' + error_kind + '\n')
            f.write('* num: ' + str(len(per_error_addr[error_kind])) + '\n')
            addrs = sorted(per_error_addr[error_kind], key=lambda x: per_contract_res[x]['len'])
            f.write(', '.join(addrs) + '\n')
            f.write('\n')

def dump_details(per_contract_res):
    per_type_pub_arg_fp_addr = {}
    per_type_pub_ret_fp_addr = {}
    per_type_priv_arg_fp_addr = {}
    per_type_priv_ret_fp_addr = {}
    per_type_stor_type_fp_addr = {}

    addrs = sorted(per_contract_res.keys(), key=lambda x: per_contract_res[x]['len'])

    #file_func_pub_fp = open('./result/func_pub_fp.txt', 'wt')
    file_func_priv_fp = open('./result/func_priv_fp.txt', 'wt')
    file_func_priv_fn = open('./result/func_priv_fn.txt', 'wt')
    file_type_pub_arg_fp = open('./result/type_pub_arg_fp.txt', 'wt')
    file_type_pub_ret_fp = open('./result/type_pub_ret_fp.txt', 'wt')
    file_type_priv_arg_fp = open('./result/type_priv_arg_fp.txt', 'wt')
    file_type_priv_ret_fp = open('./result/type_priv_ret_fp.txt', 'wt')
    file_type_stor_type_fp = open('./result/type_stor_type_fp.txt', 'wt')
    file_var_priv_arg_fp = open('./result/var_priv_arg_fp.txt', 'wt')
    file_var_priv_ret_fp = open('./result/var_priv_ret_fp.txt', 'wt')

    for addr in addrs:
        res = per_contract_res[addr]
        if 'err' in res:
            continue
        # function
        func_priv_fp = res['func']['priv']['fp']
        func_priv_fn = res['func']['priv']['fn']
        #func_pub_fp = len(res['func']['pub']['fp'])
        # type
        type_priv_arg_fp = res['type']['priv']['arg']['fp']
        type_priv_ret_fp = res['type']['priv']['ret']['fp']
        type_pub_arg_fp = res['type']['pub']['arg']['fp']
        type_pub_ret_fp = res['type']['pub']['ret']['fp']
        type_stor_type_fp = res['type']['stor']['type']['fp']
        #
        var_priv_arg_fp = res['var']['priv']['arg']['fp']
        var_priv_ret_fp = res['var']['priv']['ret']['fp']

        if len(type_priv_arg_fp) > 0:
            file_type_priv_arg_fp.write('[' + addr + ']' + '\n')
        if len(type_priv_ret_fp) > 0:
            file_type_priv_ret_fp.write('[' + addr + ']' + '\n')
        if len(type_pub_arg_fp) > 0:
            file_type_pub_arg_fp.write('[' + addr + ']' + '\n')
        if len(type_pub_ret_fp) > 0:
            file_type_pub_ret_fp.write('[' + addr + ']' + '\n')
        if len(type_stor_type_fp) > 0:
            file_type_stor_type_fp.write('[' + addr + ']' + '\n')
        if len(var_priv_arg_fp) > 0:
            file_var_priv_arg_fp.write('[' + addr + ']' + '\n')
            for fp in var_priv_arg_fp:
                file_var_priv_arg_fp.write(str(fp) + '\n')
        if len(var_priv_ret_fp) > 0:
            file_var_priv_ret_fp.write('[' + addr + ']' + '\n')
            for fp in var_priv_ret_fp:
                file_var_priv_ret_fp.write(str(fp) + '\n')


        if len(func_priv_fp) > 0:
            file_func_priv_fp.write('[' + addr + ']' + '\n')
            for fp in res['func']['priv']['fp']:
                file_func_priv_fp.write(str(fp) + '\n')
        if len(func_priv_fn) > 0:
            file_func_priv_fn.write('[' + addr + ']' + '\n')
            for fn in res['func']['priv']['fn']:
                file_func_priv_fn.write(str(fn) + '\n')

        for fp in type_priv_arg_fp:
            kind, name, off, gt_params, pred_params = fp
            key = str(gt_params)
            if key not in per_type_priv_arg_fp_addr:
                per_type_priv_arg_fp_addr[key] = []
            per_type_priv_arg_fp_addr[key].append(addr)
            file_type_priv_arg_fp.write(str(fp) + '\n')
        for fp in type_priv_ret_fp:
            kind, name, off, gt_ret, pred_ret = fp
            key = str(gt_ret)
            if key not in per_type_priv_ret_fp_addr:
                per_type_priv_ret_fp_addr[key] = []
            per_type_priv_ret_fp_addr[key].append(addr)
            file_type_priv_ret_fp.write(str(fp) + '\n')
        for fp in type_pub_arg_fp:
            kind, name, off, gt_params, pred_params = fp
            key = str(gt_params)
            if key not in per_type_pub_arg_fp_addr:
                per_type_pub_arg_fp_addr[key] = []
            per_type_pub_arg_fp_addr[key].append(addr)
            file_type_pub_arg_fp.write(str(fp) + '\n')
        for fp in type_pub_ret_fp:
            kind, name, off, gt_ret, pred_ret = fp
            key = str(gt_ret)
            if key not in per_type_pub_ret_fp_addr:
                per_type_pub_ret_fp_addr[key] = []
            per_type_pub_ret_fp_addr[key].append(addr)
            file_type_pub_ret_fp.write(str(fp) + '\n')
        for fp in type_stor_type_fp:
            stor_key, gt_ty_str, pred_ty_str = fp
            key = str(gt_ty_str)
            if key not in per_type_stor_type_fp_addr:
                per_type_stor_type_fp_addr[key] = []
            per_type_stor_type_fp_addr[key].append(addr)
            file_type_stor_type_fp.write(str(fp) + '\n')

    # dump ranks
    with open('./result/type_pub_arg_fp_ranking.txt', 'wt') as f:
        for k in sorted(per_type_pub_arg_fp_addr.keys(), key=lambda x: len(per_type_pub_arg_fp_addr[x]), reverse=True):
            f.write(k + ' ' + str(len(per_type_pub_arg_fp_addr[k])) + '\n')
            f.write(', '.join(per_type_pub_arg_fp_addr[k]) + '\n')
    with open('./result/type_pub_ret_fp_ranking.txt', 'wt') as f:
        for k in sorted(per_type_pub_ret_fp_addr.keys(), key=lambda x: len(per_type_pub_ret_fp_addr[x]), reverse=True):
            f.write(k + ' ' + str(len(per_type_pub_ret_fp_addr[k])) + '\n')
            f.write(', '.join(per_type_pub_ret_fp_addr[k]) + '\n')
    with open('./result/type_priv_arg_fp_ranking.txt', 'wt') as f:
        for k in sorted(per_type_priv_arg_fp_addr.keys(), key=lambda x: len(per_type_priv_arg_fp_addr[x]), reverse=True):
            f.write(k + ' ' + str(len(per_type_priv_arg_fp_addr[k])) + '\n')
            f.write(', '.join(per_type_priv_arg_fp_addr[k]) + '\n')
    with open('./result/type_priv_ret_fp_ranking.txt', 'wt') as f:
        for k in sorted(per_type_priv_ret_fp_addr.keys(), key=lambda x: len(per_type_priv_ret_fp_addr[x]), reverse=True):
            f.write(k + ' ' + str(len(per_type_priv_ret_fp_addr[k])) + '\n')
            f.write(', '.join(per_type_priv_ret_fp_addr[k]) + '\n')
    with open('./result/type_stor_type_fp_ranking.txt', 'wt') as f:
        for k in sorted(per_type_stor_type_fp_addr.keys(), key=lambda x: len(per_type_stor_type_fp_addr[x]), reverse=True):
            f.write(k + ' ' + str(len(per_type_stor_type_fp_addr[k])) + '\n')
            f.write(', '.join(per_type_stor_type_fp_addr[k]) + '\n')

import argparse

def main():
    global hex_dir
    global out_dir
    global func_gt_dir
    global stor_gt_dir
    parser = argparse.ArgumentParser()
    parser.add_argument('--cut', type=int, default=0, help='cut off the number of addresses to process')
    parser.add_argument('--top', action='store_true', help='only process top 10000 addresses by length')
    args = parser.parse_args()

    # load interesting addresses (e.g. sampled 1000 contracts)
    addrs = []

    import glob
    for path in glob.glob(out_dir + '*'):
        #addr = os.path.basename(path).replace('.hex', '')
        tokens = os.path.basename(path).split('.')
        addr = tokens[0]  # e.g. 0x1234567890abcdef
        addrs.append(addr)
    if False and os.path.exists('./working-addrs.txt'):
        with open('./working-addrs.txt') as f:
            for line in f:
                line = line.strip()
                if line != '':
                    addrs.append(line)
    elif False:
        print('[-] warning: no working-addrs.txt')
        raise Exception('no working-addrs.txt')
        f = get_addrs()
        for line in f:
            line = line.strip()
            if line != '':
                addrs.append(line.strip())
        addrs=addrs[:5000]
    if args.cut != 0:
        addrs = addrs[:args.cut] # sampling
    if args.top:
        per_addr_len = {}
        for addr in addrs:
            hex_path = hex_dir + addr + '.hex'
            with open(hex_path, 'rb') as f:
                f.seek(0, 2)
                hex_len = f.tell() // 2 # 2 bytes per hex char
            per_addr_len[addr] = hex_len
        addrs = sorted(addrs, key=lambda x: per_addr_len[x], reverse=True)
        addrs = addrs[:10000] # top 10000 by length

    print('total len:', len(addrs))
    #
    pool = multiprocessing.Pool(processes=4, initializer=init_worker)
    #pool = multiprocessing.Pool(processes=80)
    # general
    total_evaluated = 0
    total_error = 0
    total_time = 0
    total_time_cfg_only = 0
    total_time_type = 0
    # func
    total_func_priv_tp = 0
    total_func_priv_fp = 0
    total_func_priv_fn = 0
    total_func_pub_tp = 0
    total_func_pub_fp = 0
    total_func_pub_fn = 0
    # type
    total_type_priv_arg_tp = 0
    total_type_priv_arg_fp = 0
    total_type_priv_arg_fn = 0
    total_type_priv_ret_tp = 0
    total_type_priv_ret_fp = 0
    total_type_priv_ret_fn = 0
    total_type_pub_arg_tp = 0
    total_type_pub_arg_fp = 0
    total_type_pub_arg_fn = 0
    total_type_pub_ret_tp = 0
    total_type_pub_ret_fp = 0
    total_type_pub_ret_fn = 0
    total_type_stor_var_tp = 0
    total_type_stor_var_fp = 0
    total_type_stor_var_fn = 0
    total_type_stor_type_tp = 0
    total_type_stor_type_fp = 0
    total_type_stor_type_fn = 0
    total_var_pub_arg_tp = 0
    total_var_pub_arg_fp = 0
    total_var_pub_arg_fn = 0
    total_var_pub_ret_tp = 0
    total_var_pub_ret_fp = 0
    total_var_pub_ret_fn = 0
    total_var_priv_arg_tp = 0
    total_var_priv_arg_fp = 0
    total_var_priv_arg_fn = 0
    total_var_priv_ret_tp = 0
    total_var_priv_ret_fp = 0
    total_var_priv_ret_fn = 0
    #
    per_contract_res = {}
    per_error_addr = {}
    """
    per_type_pub_arg_fp_addr = {}
    per_type_pub_ret_fp_addr = {}
    per_type_priv_arg_fp_addr = {}
    per_type_priv_ret_fp_addr = {}
    per_type_stor_fp_addr = {}
    per_type_stor_fn_addr = {}
    """

    os.makedirs('./result/', exist_ok=True)

    #addrs = [ '0x00000000000008a2729597332f9a33757f6468a6']
    addrs.sort()
    if timid_mode:
        addrs = addrs[:TIMID_NUM]

    print('total addrs:', len(addrs))

    #addrs = [ '0x000deabc2305cd12083a05fd936d949a233b3f7c' ]
    #addrs = [ '0x00000000000000adc04c56bf30ac9d3c0aaf14dc' ]

    for res in pool.imap_unordered(worker_safe, addrs):
        if res == None: # FIXME: check this
            continue
        addr = res['addr']
        per_contract_res[addr] = res
        # general
        err = res['err'] if 'err' in res else None
        if err != None:
            total_error += 1
            if err not in per_error_addr:
                per_error_addr[err] = []
            per_error_addr[err].append(addr)
            continue
        total_evaluated += 1
        elapsed_time = res['time']
        elapsed_time_cfg_only = res['time_cfg_only']
        elapsed_time_type = res['time_type']
        total_time += elapsed_time
        total_time_cfg_only += elapsed_time_cfg_only
        total_time_type += elapsed_time_type
        # function recovery
        total_func_priv_tp += len(res['func']['priv']['tp'])
        total_func_priv_fp += len(res['func']['priv']['fp'])
        total_func_priv_fn += len(res['func']['priv']['fn'])
        total_func_pub_tp += len(res['func']['pub']['tp'])
        total_func_pub_fp += len(res['func']['pub']['fp'])
        total_func_pub_fn += len(res['func']['pub']['fn'])
        # type recovery
        total_type_priv_arg_tp += len(res['type']['priv']['arg']['tp'])
        total_type_priv_arg_fp += len(res['type']['priv']['arg']['fp'])
        total_type_priv_arg_fn += len(res['type']['priv']['arg']['fn'])
        total_type_priv_ret_tp += len(res['type']['priv']['ret']['tp'])
        total_type_priv_ret_fp += len(res['type']['priv']['ret']['fp'])
        total_type_priv_ret_fn += len(res['type']['priv']['ret']['fn'])
        total_type_pub_arg_tp += len(res['type']['pub']['arg']['tp'])
        total_type_pub_arg_fp += len(res['type']['pub']['arg']['fp'])
        total_type_pub_arg_fn += len(res['type']['pub']['arg']['fn'])
        total_type_pub_ret_tp += len(res['type']['pub']['ret']['tp'])
        total_type_pub_ret_fp += len(res['type']['pub']['ret']['fp'])
        total_type_pub_ret_fn += len(res['type']['pub']['ret']['fn'])
        total_type_stor_var_tp += len(res['type']['stor']['var']['tp'])
        total_type_stor_var_fp += len(res['type']['stor']['var']['fp'])
        total_type_stor_var_fn += len(res['type']['stor']['var']['fn'])
        total_type_stor_type_tp += len(res['type']['stor']['type']['tp'])
        total_type_stor_type_fp += len(res['type']['stor']['type']['fp'])
        total_type_stor_type_fn += len(res['type']['stor']['type']['fn'])
        total_var_pub_arg_tp += len(res['var']['pub']['arg']['tp'])
        total_var_pub_arg_fp += len(res['var']['pub']['arg']['fp'])
        total_var_pub_arg_fn += len(res['var']['pub']['arg']['fn'])
        total_var_pub_ret_tp += len(res['var']['pub']['ret']['tp'])
        total_var_pub_ret_fp += len(res['var']['pub']['ret']['fp'])
        total_var_pub_ret_fn += len(res['var']['pub']['ret']['fn'])
        total_var_priv_arg_tp += len(res['var']['priv']['arg']['tp'])
        total_var_priv_arg_fp += len(res['var']['priv']['arg']['fp'])
        total_var_priv_arg_fn += len(res['var']['priv']['arg']['fn'])
        total_var_priv_ret_tp += len(res['var']['priv']['ret']['tp'])
        total_var_priv_ret_fp += len(res['var']['priv']['ret']['fp'])
        total_var_priv_ret_fn += len(res['var']['priv']['ret']['fn'])
        #

    res = {}
    res['total_time'] = total_time
    res['total_time_cfg_only'] = total_time_cfg_only
    res['total_evaluated'] = total_evaluated
    res['total_error'] = total_error
    res['total_number'] = total_evaluated + total_error
    res['total_mean_time'] = total_time / total_evaluated if total_evaluated > 0 else 0
    res['total_mean_time_cfg_only'] = total_time_cfg_only / total_evaluated if total_evaluated > 0 else 0
    res['total_mean_time_type'] = total_time_type / total_evaluated if total_evaluated > 0 else 0
    res['total_error_rate'] = total_error / (total_evaluated + total_error)
    res['func'] = {
        'pub': {
            'tp': total_func_pub_tp,
            'fp': total_func_pub_fp,
            'fn': total_func_pub_fn,
            'precision': total_func_pub_tp / (total_func_pub_tp + total_func_pub_fp) if total_func_pub_tp + total_func_pub_fp > 0 else 0,
            'recall': total_func_pub_tp / (total_func_pub_tp + total_func_pub_fn) if total_func_pub_tp + total_func_pub_fn > 0 else 0,
            'f1': 2 * total_func_pub_tp / (2 * total_func_pub_tp + total_func_pub_fp + total_func_pub_fn) if total_func_pub_tp + total_func_pub_fp + total_func_pub_fn > 0 else 0,
        },
        'priv': {
            'tp': total_func_priv_tp,
            'fp': total_func_priv_fp,
            'fn': total_func_priv_fn,
            'precision': total_func_priv_tp / (total_func_priv_tp + total_func_priv_fp) if total_func_priv_tp + total_func_priv_fp > 0 else 0,
            'recall': total_func_priv_tp / (total_func_priv_tp + total_func_priv_fn) if total_func_priv_tp + total_func_priv_fn > 0 else 0,
            'f1': 2 * total_func_priv_tp / (2 * total_func_priv_tp + total_func_priv_fp + total_func_priv_fn) if total_func_priv_tp + total_func_priv_fp + total_func_priv_fn > 0 else 0,
        },
    },
    res['var'] = {
        'pub': {
            'arg': {
                'tp': total_var_pub_arg_tp,
                'fp': total_var_pub_arg_fp,
                'fn': total_var_pub_arg_fn,
                'precision': total_var_pub_arg_tp / (total_var_pub_arg_tp + total_var_pub_arg_fp) if total_var_pub_arg_tp + total_var_pub_arg_fp > 0 else 0,
                #'recall': total_var_pub_arg_tp / (total_var_pub_arg_tp + total_var_pub_arg_fn) if total_var_pub_arg_tp + total_var_pub_arg_fn > 0 else 0,
                #'f1': 2 * total_var_pub_arg_tp / (2 * total_var_pub_arg_tp + total_var_pub_arg_fp + total_var_pub_arg_fn) if total_func_priv_tp + total_func_priv_fp + total_func_priv_fn > 0 else 0,
            },
            'ret': {
                'tp': total_var_pub_ret_tp,
                'fp': total_var_pub_ret_fp,
                'fn': total_var_pub_ret_fn,
                'precision': total_var_pub_ret_tp / (total_var_pub_ret_tp + total_var_pub_ret_fp) if total_var_pub_ret_tp + total_var_pub_ret_fp > 0 else 0,
                #'recall': total_func_priv_tp / (total_func_priv_tp + total_func_priv_fn) if total_func_priv_tp + total_func_priv_fn > 0 else 0,
                #'f1': 2 * total_func_priv_tp / (2 * total_func_priv_tp + total_func_priv_fp + total_func_priv_fn) if total_func_priv_tp + total_func_priv_fp + total_func_priv_fn > 0 else 0,
            },
        },
        'priv': {
            'arg': {
                'tp': total_var_priv_arg_tp,
                'fp': total_var_priv_arg_fp,
                'fn': total_var_priv_arg_fn,
                'precision': total_var_priv_arg_tp / (total_var_priv_arg_tp + total_var_priv_arg_fp) if total_var_priv_arg_tp + total_var_priv_arg_fp > 0 else 0,
                #'recall': total_type_stor_type_tp / (total_type_stor_type_tp + total_type_stor_type_fn) if total_type_stor_type_tp + total_type_stor_type_fn > 0 else 0,
                #'f1': 2 * total_type_stor_type_tp / (2 * total_type_stor_type_tp + total_type_stor_type_fp + total_type_stor_type_fn) if total_func_pub_tp + total_func_pub_fp + total_func_pub_fn > 0 else 0,
            },
            'ret': {
                'tp': total_var_priv_ret_tp,
                'fp': total_var_priv_ret_fp,
                'fn': total_var_priv_ret_fn,
                'precision': total_var_priv_ret_tp / (total_var_priv_ret_tp + total_var_priv_ret_fp) if total_var_priv_ret_tp + total_var_priv_ret_fp > 0 else 0,
                #'recall': total_type_stor_type_tp / (total_type_stor_type_tp + total_type_stor_type_fn) if total_type_stor_type_tp + total_type_stor_type_fn > 0 else 0,
                #'f1': 2 * total_type_stor_type_tp / (2 * total_type_stor_type_tp + total_type_stor_type_fp + total_type_stor_type_fn) if total_func_pub_tp + total_func_pub_fp + total_func_pub_fn > 0 else 0,
            },
        }
    },
    res['type'] = {
        'pub': {
            'arg': {
                'tp': total_type_pub_arg_tp,
                'fp': total_type_pub_arg_fp,
                'fn': total_type_pub_arg_fn,
                'precision': total_type_pub_arg_tp / (total_type_pub_arg_tp + total_type_pub_arg_fp) if total_type_pub_arg_tp + total_type_pub_arg_fp > 0 else 0,
                #'recall': total_type_pub_arg_tp / (total_type_pub_arg_tp + total_type_pub_arg_fn) if total_type_pub_arg_tp + total_type_pub_arg_fn > 0 else 0,
                #'f1': 2 * total_type_pub_arg_tp / (2 * total_type_pub_arg_tp + total_type_pub_arg_fp + total_type_pub_arg_fn) if total_type_pub_arg_tp + total_type_pub_arg_fp + total_type_pub_arg_fn > 0 else 0,
            },
            'ret': {
                'tp': total_type_pub_ret_tp,
                'fp': total_type_pub_ret_fp,
                'fn': total_type_pub_ret_fn,
                'precision': total_type_pub_ret_tp / (total_type_pub_ret_tp + total_type_pub_ret_fp) if total_type_pub_ret_tp + total_type_pub_ret_fp > 0 else 0,
                #'recall': total_type_pub_ret_tp / (total_type_pub_ret_tp + total_type_pub_ret_fn) if total_type_pub_ret_tp + total_type_pub_ret_fn > 0 else 0,
                #'f1': 2 * total_type_pub_ret_tp / (2 * total_type_pub_ret_tp + total_type_pub_ret_fp + total_type_pub_ret_fn) if total_func_priv_tp + total_func_priv_fp + total_func_priv_fn > 0 else 0,
            },
        },
        'priv': {
            'arg': {
                'tp': total_type_priv_arg_tp,
                'fp': total_type_priv_arg_fp,
                'fn': total_type_priv_arg_fn,
                'precision': total_type_priv_arg_tp / (total_type_priv_arg_tp + total_type_priv_arg_fp) if total_type_priv_arg_tp + total_type_priv_arg_fp > 0 else 0,
                #'recall': total_type_priv_arg_tp / (total_type_priv_arg_tp + total_type_priv_arg_fn) if total_type_priv_arg_tp + total_type_priv_arg_fn > 0 else 0,
                #'f1': 2 * total_type_priv_arg_tp / (2 * total_type_priv_arg_tp + total_type_priv_arg_fp + total_type_priv_arg_fn) if total_func_pub_tp + total_func_pub_fp + total_func_pub_fn > 0 else 0,
            },
            'ret': {
                'tp': total_type_priv_ret_tp,
                'fp': total_type_priv_ret_fp,
                'fn': total_type_priv_ret_fn,
                'precision': total_type_priv_ret_tp / (total_type_priv_ret_tp + total_type_priv_ret_fp) if total_type_priv_ret_tp + total_type_priv_ret_fp > 0 else 0,
                #'recall': total_type_priv_ret_tp / (total_type_priv_ret_tp + total_type_priv_ret_fn) if total_type_priv_ret_tp + total_type_priv_ret_fn > 0 else 0,
                #'f1': 2 * total_type_priv_ret_tp / (2 * total_type_priv_ret_tp + total_type_priv_ret_fp + total_type_priv_ret_fn) if total_func_pub_tp + total_func_pub_fp + total_func_pub_fn > 0 else 0,
            },
        },
        'stor': {
            'var': {
                'tp': total_type_stor_var_tp,
                'fp': total_type_stor_var_fp,
                'fn': total_type_stor_var_fn,
                'precision': total_type_stor_var_tp / (total_type_stor_var_tp + total_type_stor_var_fp) if total_type_stor_var_tp + total_type_stor_var_fp > 0 else 0,
                'recall': total_type_stor_var_tp / (total_type_stor_var_tp + total_type_stor_var_fn) if total_type_stor_var_tp + total_type_stor_var_fn > 0 else 0,
                'f1': 2 * total_type_stor_var_tp / (2 * total_type_stor_var_tp + total_type_stor_var_fp + total_type_stor_var_fn) if total_func_pub_tp + total_func_pub_fp + total_func_pub_fn > 0 else 0,
            },
            'type': {
                'tp': total_type_stor_type_tp,
                'fp': total_type_stor_type_fp,
                'fn': total_type_stor_type_fn,
                'precision': total_type_stor_type_tp / (total_type_stor_type_tp + total_type_stor_type_fp) if total_type_stor_type_tp + total_type_stor_type_fp > 0 else 0,
                #'recall': total_type_stor_type_tp / (total_type_stor_type_tp + total_type_stor_type_fn) if total_type_stor_type_tp + total_type_stor_type_fn > 0 else 0,
                #'f1': 2 * total_func_pub_tp / (2 * total_func_pub_tp + total_func_pub_fp + total_func_pub_fn) if total_func_pub_tp + total_func_pub_fp + total_func_pub_fn > 0 else 0,
            },
        }
    }
    with open('./result/overall.json', 'wt') as f:
        json.dump(res, f, indent=4)
    print('[*] dumped eval_result.json')

    pl = []
    pl.append(multiprocessing.Process(target=dump_errors, args=(per_error_addr, per_contract_res)))
    pl.append(multiprocessing.Process(target=dump_details, args=(per_contract_res,)))
    #pl.append(multiprocessing.Process(target=dump_type__fp, args=(per_contract_res,)))
    #pl.append(multiprocessing.Process(target=dump_type_ret_fp, args=(per_contract_res,)))
    for p in pl:
        p.start()
    print('[*] started to dump details')
    for p in pl:
        p.join()

    print('[*] done')

if __name__ == '__main__':
    main()