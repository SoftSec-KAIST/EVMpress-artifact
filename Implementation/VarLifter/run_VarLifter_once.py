#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sat Jun 22 21:38:18 2024

@author: lyc
"""

import io
import sys
import time
import re
from type_analyzer_for_state_variables import RulesForPublicStateVars
import path_through_function
import function_signature_hash_extractor
from variables_read_write_analysis import Analyzer
import vaty_analyzer_for_public_function
from disassembler import Disassembler
from missing_slot_analysis import MissingSlot
from VaTy_Lifter import VaTyLifter

import errno
import os
import signal
from functools import wraps
import functools
from threading import Thread

#@timeout_decorator.timeout(120) # 120 seconds
def run_analysis(addr, path, out):
    if not os.path.exists(path):
        print(f"File {path} does not exist.")
        return
    if os.path.exists(out):
        print(f"File {out} already exists.")
        return

    with open(path) as f:
        line = f.readline().strip()
        if line.startswith('0x'):
            line = line[2:]
    dis = Disassembler(line)
    asm_path = './asm/' + addr + '.asm'

    #print(asm_path)
    """ emptying the out asm file"""
    with open(asm_path, 'w') as f:
        pass
    dis.debug_bytecodes(asm_path)

    start_time = time.time()
    VaTy_lift = VaTyLifter(asm_path)
    public_states_VaTy = VaTy_lift.states_functions_separate()
    public_functions_VaTy = VaTy_lift.public_function_lift()

    slot_list = []
    for item in public_states_VaTy:
        pattern_1 = r'slot\((0x[0-9A-Fa-f]+)\)'
        match_1 = re.findall(pattern_1, item)
        if match_1:
            for match in match_1:
                slot_list.append(match)

    for item in public_functions_VaTy:
        pattern_2 = r'slot\((0x[0-9A-Fa-f]+)\)'
        match_2 = re.findall(pattern_2, item)
        if match_2:
            for match in match_2:
                slot_list.append(match)

    sorted_slot_list = sorted(slot_list, key=lambda x: int(x, 16))
    missing_slots = []
    if len(sorted_slot_list) > 0 and sorted_slot_list[0] == '0x2':
        missing_slots.append('0x1')
        missing_slots.append('0x0')
    if len(sorted_slot_list) > 0 and sorted_slot_list[0] == '0x1':
        missing_slots.append('0x0')
    for i in range(len(sorted_slot_list) - 1):
        current_slot = int(sorted_slot_list[i], 16)
        next_slot = int(sorted_slot_list[i + 1], 16)
        if next_slot - current_slot > 1:
            missing_slots.extend([hex(slot) for slot in range(current_slot + 1, next_slot)])
    for slot in missing_slots:
        public_states_VaTy.append(MissingSlot(slot).slot_search(asm_path))

    with open(out, "w") as f:
        for item in public_states_VaTy:
            f.write(item + "\n")
        for item in public_functions_VaTy:
            f.write(item + "\n")
        end_time = time.time()
        run_time = end_time - start_time
        f.write(f"Time Consumption: {run_time:.6f} S" + "\n")

def worker(addr, in_path, out_path):
    try:
        run_analysis(addr, in_path, out_path)
    except Exception as e:
        open(out_path, "w").write(f"Error: {e}")


def filter_already_done(addrs):
    not_done = []
    for addr in addrs:
        out_path = OUT_DIR + addr + '.txt'
        if not os.path.exists(out_path):
            not_done.append(addr)
    return not_done

def main():
    #addrs = open(SAMPLES_PATH, "r").readlines()
    #addrs = [addr.strip() for addr in addrs]

    import glob
    hex_pathes = glob.glob(HEX_DIR + "/*.hex")
    addrs = [os.path.basename(path).split(".")[0] for path in hex_pathes]

    addrs = filter_already_done(addrs)

    #addrs = [ '0x1566283d67356420cff16246728fb8cfcd7fa261' ]

    # multiproc
    from multiprocessing import Pool
    pool = Pool(PROCESSES)
    pool.starmap(worker, [(addr, HEX_DIR + "/" + addr.strip() + '.hex', OUT_DIR + addr.strip() + '.txt') for addr in addrs])

    print('done')

if __name__ == '__main__':
    import sys
    args = sys.argv[1:]
    # addr, in_path, out_path
    worker(args[0], args[1], args[2])