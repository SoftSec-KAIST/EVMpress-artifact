import os
import sys

def load_error(err_path):
    errors = []
    with open(err_path) as f:
        for line in f.readlines():
            line = line.strip()
            tokens = line.split(': ', 1)
            addr = tokens[0]
            msg = tokens[1]
            if 'assert token == code' in msg:
                errors.append((addr, 'mismatch'))
            elif 'KeyError: \'contracts\'':
                errors.append((addr, 'contracts'))
            else:
                print(msg)
                break
    return errors

def main(err_path):
    errors = load_error(err_path)
    mismatch = 0
    contracts = 0

    for addr, err in errors:
        if err == 'mismatch':
            mismatch += 1
        elif err == 'contracts':
            contracts += 1
    print('[*] Mismatch: %d' % mismatch)
    print('[*] Contracts: %d' % contracts)

if __name__ == '__main__':
    err_path = sys.argv[1]
    main(err_path)
