
import glob
import os
import json
import multiprocessing
import time
import ast

RES_DIR = '/data5/jidoc01/VarLifter/250516/'
GT_DIR = '/data5/evm/gt_storage_final/'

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

def parse_output(t, output_func_info):
    m = output_func_info
    for line in t.split('\n'):
        line = line.strip()
        if line == '':
            continue
        if line.startswith('Time Consumption: '):
            # Time Consumption: 40.528031 S
            elapsed = line[len('Time Consumption: '):].strip()
            elapsed = elapsed.replace(' S', '')
            elapsed = float(elapsed)
            m['elapsed'] = elapsed
            continue
        if line.startswith('<'):
            line = line.replace(':', ' ') # there can be two types of delimiter: ':' or ' '
            tail = line[line.find(' ') + 1:]
            infos = []
            if tail.startswith('['): #multiple
                # parse [ 'a', 'b', 'c', ... ]
                # there can be '{', '[', and '''
                depth = 0
                inside = tail[1:-1]
                i = 0
                parsed = ast.literal_eval(tail)
                infos = parsed
            else: #single
                infos.append(tail)

            for info in infos:
                prefix = '//slot('
                # remove suffices such as " private", ...
                info = info.replace(' private', '')
                # ignore if it does not contain any type info
                i = info.find(prefix)
                if i == -1:
                    continue
                if info.startswith('struct'):
                    i = info.find('{')
                    j = -1
                    elems = info[i+1:j]
                    elems = ast.literal_eval(elems)
                    # just extract the first slot
                    first_elem = elems[0]
                    i = first_elem.find(prefix)
                    j = first_elem.find(')', i)
                    slot = first_elem[i + len(prefix):j]
                    slot = int(slot,16)
                    # and gather the type strings only from the elements
                    ty_str = '(' + ', '.join([elem[:elem.find(' //slot')] for elem in elems]) + ')'
                else:
                    j = info.find(')', i)
                    #print(info)
                    slot = info[i + len(prefix):j]
                    slot = int(slot, 16)
                    ty_str = info[:info.find(' //slot')]
                """
                if slot not in m:
                    m[slot] = set()
                #ty_str = norm_ty_str(ty_str)
                m[slot].add(ty_str)
                """
                # dont use set
                # we use the last prediction
                m[slot] = ty_str

        elif line.startswith('missing slot'):
            prefix = 'missing slot('
            i = line.find(prefix)
            j = line.find(')', i)
            slot = line[i + len(prefix):j]
            slot = int(slot,16)
            #m[slot] = set(['uint'])
            m[slot] = 'uint'
        else:
            pass
    return m

def worker(arg):
    #dir_path, sigs = arg
    dir_path = arg
    addr = os.path.basename(dir_path).split('.')[0]
    res = {
        'addr': addr,
        'data': {},
    }

    gt_path = os.path.join(GT_DIR, f'{addr}.json')
    if not os.path.exists(gt_path):
        raise Exception(f'GT file not found for {addr}')
    with open(gt_path, 'rt') as f:
        labels = {}
        gt_json = json.load(open(gt_path, 'rt'))
        for n in gt_json:
            slot_int = n['slot']
            off_int = n['offset']
            key = slot_int, off_int
            labels[key] = n

    output_func_info = {}

    # output: public function
    if not os.path.exists(dir_path):
        # maybe error in decompilation
        res['error'] = 'file not found'
        return res
    with open(dir_path, 'rt') as f:
        t = f.read().strip()
        if t.startswith('Error:'):
            res['error'] = t
            return res
        parse_output(t, output_func_info)
        res['data']['elapsed']=output_func_info['elapsed']
        #print(t)
        #raise Exception()

    def inc(func_kind, eval_kind, a):
        if func_kind not in res:
            res[func_kind] = {}
        if eval_kind not in res[func_kind]:
            res[func_kind][eval_kind] = {}
        if a not in res[func_kind][eval_kind]:
            res[func_kind][eval_kind][a] = 0
        res[func_kind][eval_kind][a] += 1

    # 1. output-aspect
    for slot_int in output_func_info:
        pred = output_func_info[slot_int]
        # we consider that its offset is zero
        off = 0
        key = slot_int, off
        if key not in labels: # fp
            inc('var', '', 'fp')
        else:
            label = labels[key]
            gt_ty_str = convert_to_gt_str([label])[0]

            gt_ty_str = normalize_type_str(gt_ty_str)
            pred_ty_str = normalize_type_str(pred)

            if gt_ty_str != pred_ty_str: # fp
                #print(res['addr'], 'fp', gt_ty_str, pred_ty_str)
                inc('var', '', 'fp')
            else:
                inc('var', '', 'tp')

    # 2. gt-aspect
    for label in labels:
        slot_int = n['slot']
        #off_int = n['offset']
        if slot_int not in output_func_info: # fn
            inc('var', '', 'fn')
        else:
            pass

    return res

def main():
    start_time = time.time()
    pool = multiprocessing.Pool(processes=80)

    res = {
        'var': {
            '':{
                'tp': 0,
                'fp': 0,
                'fn': 0,
            }
        },
        'data': {
            'total': 0,
            'errors': 0,
            'time': 0.0,
            'avg_time': 0.0,
        }
    }

    res_files = glob.glob(f'{RES_DIR}/*.txt')
    #res_files = res_files[:100]
    res['data']['total'] = len(res_files)

    error_freq = {}
    def inc_error_freq(key):
        if key not in error_freq:
            error_freq[key] = 0
        error_freq[key] += 1

    #args = [ (path, sigs) for path in res_files ]
    for curr_res in pool.imap_unordered(worker, res_files):
        if curr_res == None: # skip errors
            res['data']['errors'] += 1
            inc_error_freq('None')
            continue
        if 'error' in curr_res:
            res['data']['errors'] += 1
            inc_error_freq(curr_res['error'])
            continue
        res['data']['time'] += curr_res['data']['elapsed']
        for category in curr_res:
            if category == 'addr' or category == 'data':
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

    # time
    non_errors = res['data']['total'] - res['data']['errors']
    res['data']['error_rate'] = res['data']['errors'] / res['data']['total'] if res['data']['total'] > 0 else 0
    res['data']['avg_time'] = res['data']['time'] / non_errors if non_errors > 0 else 0
    # sort by nums
    res['data']['error_freq'] = sorted(error_freq.items(), key=lambda x: x[1], reverse=True)

    with open('./results.json', 'wt') as f:
        json.dump(res, f, indent=4)

    end_time = time.time()
    print(f'Total time taken: {end_time - start_time} seconds')

if __name__ == '__main__':
    main()
