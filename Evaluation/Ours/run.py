import multiprocessing
import glob
import time
import subprocess
import json
import os
from common import *

logical = multiprocessing.cpu_count() # ex: 88
half = logical // 2
per_worker_cpus = 4
workers = 88 // 2 - 2 # workers = int(logical * 0.9) // per_worker_cpus
cpusets = []

for i in range(0, workers * per_worker_cpus, per_worker_cpus//2):
    cpuset = [ i + j for j in range(per_worker_cpus//2) ] + [ i + j + half for j in range(per_worker_cpus//2) ]
    cpusets.append(cpuset)

if brave_mode:
    workers = 1

def init_worker():
    if brave_mode:
        return
    wid = multiprocessing.current_process()._identity[0] # 1, 2, ...
    idx = wid - 1
    cpuset = cpusets[idx]
    os.sched_setaffinity(0, cpuset)

def worker(contract_file):
    print(f'[+] Processing {contract_file}...')
    addr = os.path.basename(contract_file).split('.')[0]
    hex_path = contract_file
    out_path = os.path.join(RES_DIR, f'{addr}.json')
    try:
        print(f'[+] Processing {addr}...')
        args = ["dotnet", PROC_PATH + ".dll", hex_path, out_path]
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        out, err = proc.communicate(timeout=TIMEOUT_SEC)
        if err:
            res = {
                'Error': err.decode('utf-8'),
            }
            with open(out_path, 'w') as f:
                json.dump(res, f)
    except subprocess.TimeoutExpired:
        proc.kill()
        res = {
            'Error': f'Timeout',
        }
        with open(out_path, 'w') as f:
            json.dump(res, f)


def main():
    if not os.path.exists(RES_DIR):
        os.makedirs(RES_DIR, exist_ok=True)
    os.chdir(PROC_DIR)
    if os.system('dotnet build -c Release') != 0:
        raise RuntimeError("Failed to build EVMpress. Check the build process.")
    pool = multiprocessing.Pool(processes=workers, initializer=init_worker)
    contract_files = glob.glob(os.path.join(HEX_DIR, '*.hex'))
    contract_files.sort()
    if timid_mode:
        contract_files = contract_files[:TIMID_NUM]
    if retry_mode:
        new_contract_files = []
        for contract_path in contract_files:
            addr = os.path.basename(contract_path).split('.')[0]
            res_path = os.path.join(RES_DIR, f'{addr}.json')
            j = json.load(open(res_path, 'r'))
            if 'Error' in j:
                addr = os.path.basename(res_path).split('.')[0]
                new_contract_files.append(os.path.join(HEX_DIR, addr + '.hex'))
        contract_files = new_contract_files
    start_time = time.time()
    print(f'[+] Starting processing of {len(contract_files)} files...')
    counter = 0
    for _ in pool.imap_unordered(worker, contract_files):
        counter += 1
        if counter % 100 == 0:
            print(f"[+] Processed {counter} files...")
        pass
    end_time = time.time()
    print(f"[+] Processed {len(contract_files)} files in {end_time - start_time:.2f} seconds")

if __name__ == "__main__":
    main()