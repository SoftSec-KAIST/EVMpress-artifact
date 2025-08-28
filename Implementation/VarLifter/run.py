import os
import subprocess

HEX_DIR = "/data5/evm/bytecode_final/"
OUT_DIR = "/data5/jidoc01/VarLifter/250516/" # "/data1/jidoc01/VarLifter/"
PROCESSES = 80
TIMEOUT_SEC = 60 * 60

if os.path.exists(OUT_DIR) == False:
    os.makedirs(OUT_DIR)

def worker(addr, in_path, out_path):
    args = [ 'python3', 'run_VarLifter_once.py', addr, in_path, out_path ]
    try: # timeout module -> subprocess with timeout
        p = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        stdout, stderr = p.communicate(timeout=TIMEOUT_SEC)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()
        # handle timeout
        open(out_path, "w").write(f"Error: timeout")
    except Exception as e:
        # handle other exceptions
        print(addr, e)

def main():
    import glob
    hex_pathes = glob.glob(HEX_DIR + "/*.hex")
    addrs = [os.path.basename(path).split(".")[0] for path in hex_pathes]

    # filter out contracts already finished
    def filter_already_done(addrs):
        not_done = []
        for addr in addrs:
            out_path = OUT_DIR + addr + '.txt'
            if not os.path.exists(out_path):
                not_done.append(addr)
        return not_done
    addrs = filter_already_done(addrs)

    # multiproc
    from multiprocessing import Pool
    pool = Pool(PROCESSES)
    pool.starmap(worker, [(addr, HEX_DIR + "/" + addr.strip() + '.hex', OUT_DIR + addr.strip() + '.txt') for addr in addrs])

    print('done')

if __name__ == '__main__':
    main()