import glob
import json
import multiprocessing
from common import *

logical = multiprocessing.cpu_count() # ex: 88
half = logical // 2
os.sched_setaffinity(0, [ half - 1, half - 1 + half ]) # Use the last core pair.

def get_gt_path(gt_dir, addr):
    return os.path.join(gt_dir, f'{addr}.json')

def read_gt(gt_dir, addr):
    gt_path = get_gt_path(gt_dir, addr)
    if not os.path.exists(gt_path):
        raise Exception(f"Ground truth file not found for address {addr} at {gt_path}")
    with open(gt_path, 'r') as f:
        return json.load(f)

class ClassicGTReader():
    def __init__(self, addr):
        self.addr = addr
        self.gt = read_gt(OLD_GT_DIR, addr) # this is a list of function information
        """ Set up a map for quick access by (hex string) offset. """
        self.map = {}
        for func_info in self.gt:
            offsets = func_info['offsets']
            offset = offsets[0]
            offset = int(offset, 16) if type(offset) is not int else offset # string to int
            offset = hex(offset) # int to hex
            self.map[offset] = func_info

    def get_func_addresses(self):
        return self.map.keys()

    def get_func_kind(self, func_addr):
        """ Returns 'priv' and 'pub'. """
        func_info = self.map[func_addr]
        is_yul = func_info['isYul']
        if is_yul:
            return 'priv'
        else:
            vis = func_info['visibility']
            if vis == 'public':
                return 'pub'
            elif vis == 'external' or vis == 'default':
                return 'pub'
            elif vis == 'private' or vis == 'internal':
                return 'priv'
            else:
                raise Exception(f"Unknown visibility {vis} for function {func_addr} in contract {self.addr}")

class GTReader():
    """ TODO: Move into a separate file. """
    def __init__(self, addr):
        self.addr = addr
        self.gt = read_gt(GT_DIR, addr)

    def get_func_addresses(self):
        addrs = self.gt.keys() # strings with decimal addresses
        # Convert into hex formats.
        addrs = map(lambda addr: int(addr), addrs)
        addrs = map(lambda addr: hex(addr), addrs)
        return list(addrs)

    def get_func_info(self, func_addr):
        func_addr = int(func_addr, 16)
        func_addr = str(func_addr) # Convert to string for lookup
        return self.gt[func_addr]

    def get_func_kind(self, func_addr):
        """ Returns 'priv' and 'pub'. """
        func_info = self.get_func_info(func_addr)
        if 'isYul' in func_info and func_info['isYul']:
            return 'priv'
        elif 'visibility' in func_info:
            vis = func_info['visibility']
            is_stor = func_info['isStorage']
            if is_stor: # TODO: storage variable should be treated specially.
                return 'pub'
            if vis == 'public':
                return 'pub'
            elif vis == 'external':
                return 'pub'
            elif vis == 'private' or vis == 'internal':
                return 'priv'
            else:
                raise Exception(f"Unknown visibility {vis} for function {func_addr} in contract {self.addr}")
        else:
            raise Exception(f"Function {func_addr} in contract {self.addr} does not have visibility information.")

class PredReader():
    """ Reads the prediction results from the JSON files. """
    def __init__(self, path):
        self.pred_path = path
        with open(self.pred_path, 'r') as f:
            self.pred = json.load(f)

    def get_error(self):
        """ Returns the error message if any, otherwise None. """
        return self.pred.get('Error', None)

    def get_func_addresses(self):
        """ Returns a list of function addresses in hex format. """
        addrs = []
        for func_addr in self.pred['Funcs']:
            func_kind = self.pred['Funcs'][func_addr]
            if func_kind == 'shared':
                continue
            addrs.append(func_addr)
        return addrs

    def get_func_kind(self, func_addr):
        kind = self.pred['Funcs'][func_addr]
        if kind == 'pub': return 'pub'
        elif kind == 'priv': return 'priv'
        elif kind == 'shared': return None
        else: raise Exception(f"Unknown function kind {kind} for address {func_addr} in prediction {self.pred_path}")

    def get_contract_addr(self):
        """ Returns the contract address in hex format. """
        return self.pred['Addr']

class Evaluation:
    def __init__(self):
        self.tp = 0
        self.fp = 0
        self.fn = 0

    def inc_tp(self):
        self.tp += 1
    def inc_fp(self):
        self.fp += 1
    def inc_fn(self):
        self.fn += 1

    def get_precision(self):
        if self.tp + self.fp == 0:
            return 0.0
        return self.tp / (self.tp + self.fp)

    def get_recall(self):
        if self.tp + self.fn == 0:
            return 0.0
        return self.tp / (self.tp + self.fn)

    def get_f1(self):
        precision = self.get_precision()
        recall = self.get_recall()
        if precision + recall == 0:
            return 0.0
        return 2 * (precision * recall) / (precision + recall)

    def merge(self, other):
        self.tp += other.tp
        self.fp += other.fp
        self.fn += other.fn
        return self

contract_results = []
error_contracts = []

func_pub_eval = Evaluation()
func_priv_eval = Evaluation()

contract_path_list = glob.glob(os.path.join(HEX_DIR, '*.hex'))
contract_path_list.sort()
res_path_list = glob.glob(os.path.join(RES_DIR, '*.json'))
res_path_list.sort()
if timid_mode:
    res_path_list = res_path_list[:TIMID_NUM]

for res_path in res_path_list:
    pred_reader = PredReader(res_path)
    maybe_error = pred_reader.get_error()
    if maybe_error:
        print(f"Error in {os.path.basename(res_path)}: {maybe_error}")
        error_contracts.append(res_path)
    else:
        # Add a result to the list.
        contract_results.append(pred_reader.pred)
        contract_addr = pred_reader.get_contract_addr()
        #if contract_addr != '0x0000000000000138bd6bd34cf4a3905576f58e25':
        #    continue
        pred_func_addresses = pred_reader.get_func_addresses()
        # Read the ground truth
        #if not os.path.exists(get_gt_path(OLD_GT_DIR, contract_addr)):
        #    print(f"Ground truth not found for contract {contract_addr}. Skipping evaluation.")
        #    continue
        gt_reader = GTReader(contract_addr)
        gt_func_addresses = gt_reader.get_func_addresses()
        """ 1. gt-aspect """
        for gt_func_addr in gt_func_addresses:
            gt_func_kind = gt_reader.get_func_kind(gt_func_addr)
            # Check false-negatives
            if gt_func_addr not in pred_func_addresses:
                print(f"[{contract_addr}]: False negative - {gt_func_kind} - {gt_func_addr}")
                func_curr_eval = func_pub_eval if gt_func_kind == 'pub' else func_priv_eval
                func_curr_eval.inc_fn()
            else:
                # Check function kind prediction to decide true-positive or false-positive.
                pred_func_kind = pred_reader.get_func_kind(gt_func_addr)
                func_curr_eval = func_pub_eval if pred_func_kind == 'pub' else func_priv_eval
                if gt_func_kind == pred_func_kind:
                    if pred_func_kind == 'pub':
                        print(f"[{contract_addr}]: True positive - {gt_func_kind} - {gt_func_addr}")
                    func_curr_eval.inc_tp()
                else:
                    print(f"[{contract_addr}]: False positive - {gt_func_kind} - {pred_func_kind} - {gt_func_addr}")
                    func_curr_eval.inc_fp()
        """ 2. pred-aspect """
        for pred_func_addr in pred_reader.get_func_addresses():
            pred_func_kind = pred_reader.get_func_kind(pred_func_addr)
            # Check false-positives
            if pred_func_addr not in gt_func_addresses:
                print(f"[{contract_addr}]: False positive - {pred_func_kind} - {pred_func_addr}")
                func_curr_eval = func_pub_eval if pred_func_kind == 'pub' else func_priv_eval
                func_curr_eval.inc_fp()
            else:
                pass # Note that we already checked this function in the gt-aspect loop.

cfg_times = list(map(lambda info: info['TimeForCFG'], contract_results))
gap_times = list(map(lambda info: info['TimeForGap'], contract_results))
type_times = list(map(lambda info: info['TimeForType'], contract_results))
contract_infos_sorted_by_cfg_time = sorted(contract_results, key=lambda info: info['TimeForCFG'])

mean_time = sum(cfg_times) / len(cfg_times) if cfg_times else 0
min_time = min(cfg_times) if cfg_times else 0
max_time = max(cfg_times) if cfg_times else 0

mean_type_time = sum(type_times) / len(type_times) if type_times else 0
mean_gap_time = sum(gap_times) / len(gap_times) if gap_times else 0

print('max CFG time contract:', contract_infos_sorted_by_cfg_time[-1]['Addr'])

print(f"Total contracts with errors: {len(error_contracts)}")
print(f"Total contracts processed: {len(contract_results)}")
print(f"Mean time for CFG generation: {mean_time:.2f} seconds")
print(f"Min time for CFG generation: {min_time:.2f} seconds")
print(f"Max time for CFG generation: {max_time:.2f} seconds")

print(f"Mean time for type analysis: {mean_type_time:.2f} seconds")
print(f"Mean time for gap analysis: {mean_gap_time:.2f} seconds")
print(f"Mean time for CFG + gap: {mean_time + mean_gap_time:.2f} seconds")

""" Func prediction evaluation """
print(f"Public function precision: {func_pub_eval.get_precision():.4f}, recall: {func_pub_eval.get_recall():.4f}, F1: {func_pub_eval.get_f1():.4f}")
print(f"Private function precision: {func_priv_eval.get_precision():.4f}, recall: {func_priv_eval.get_recall():.4f}, F1: {func_priv_eval.get_f1():.4f}")