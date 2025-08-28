import json
import multiprocessing
import os
import requests
import sys
import time
import yaml

#### DO **NOT** directly fix these variables. Use configuration file instead.

addr_path = ''
key_path = ''
source_dir = ''

seq = False
sleep_sec = 0

####

num_procs = 0 # Will be automatically set by the number of API keys
keys = []
etherscan_url = 'https://api.etherscan.io/api?module=contract&action=getsourcecode&address=%s&apikey=%s'

def init(config_path):
    global addr_path, key_path, source_dir, seq, sleep_sec

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    addr_path = config['addr_path']
    key_path = config['key_path']
    source_dir = config['source_dir']
    seq = config['seq']
    sleep_sec = config['sleep_sec']

    # Init directories
    os.system('mkdir -p %s' % source_dir)

def load_addrs():
    addrs = []
    with open(addr_path) as f:
        for line in f.readlines():
            addr = line.strip()
            if os.path.exists(os.path.join(source_dir, '%s.json' % addr)):
                continue
            addrs.append(addr)
    return addrs

def load_keys():
    global num_procs

    with open(key_path) as f:
        for i, line in enumerate(f.readlines()):
            if i % 4 == 1:
                key = line.strip()
                keys.append(key)

    num_procs = len(keys)

def download_from_etherscan(key, addr):
    time.sleep(sleep_sec) # Sleep first
    url = etherscan_url % (addr, key)
    res = requests.get(url).json()
    if res['status'] == '1':
        src_info = res['result'][0]
        if src_info['ABI'] == 'Contract source code not verified':
            return src_info # Unverified
        elif len(src_info) <= 3: # For sure
            return None # API call limit
        else:
            return src_info
    elif res['status'] == '0':
        res = res['result']
        if res == 'Invalid Address format':
            return res
        else:
            return None # Invalid status
    else:
        return None # Invalid status

def save_src_info(addr, src_info):
    src_path = os.path.join(source_dir, '%s.json' % addr)
    with open(src_path, 'w') as f:
        f.write(json.dumps(src_info))

def get_key():
    if seq:
        key = keys[0]
    else:
        key_idx = multiprocessing.current_process()._identity[0]
        key = keys[key_idx % len(keys)]
    return key

def download(addr):
    key = get_key()
    tries = 0
    while True:
        try:
            tries += 1
            if tries == 11:
                break
            src_info = download_from_etherscan(key, addr)
            if src_info is not None:
                break
            else:
                continue
        except Exception as e:
            msg = str(e).replace('\n', ' ')
            print("[%s] re-estabilish the connection... %s (%s)" % (key, addr, msg))
    if tries != 11:
        save_src_info(addr, src_info)
    else:
        print('Invalid: %s' % addr)

def run(addrs):
    if seq:
        for addr in addrs:
            download(addr)
    else:
        with multiprocessing.Pool(num_procs) as pool:
            pool.map(download, addrs)

def main(config_path):
    init(config_path)
    addrs = load_addrs()
    keys = load_keys()
    start_time = time.time()
    run(addrs)
    end_time = time.time()
    print('Elapsed:', end_time - start_time)

if __name__ == '__main__':
    config_path = sys.argv[1]
    main(config_path)
