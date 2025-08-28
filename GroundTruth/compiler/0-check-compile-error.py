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
            if 'vyper' in msg:
                errors.append((addr, 'vyper'))
            elif 'Too old compiler version' in msg:
                errors.append((addr, 'old'))
            elif 'invalid literal for int' in msg:
                errors.append((addr, 'source'))
            elif 'line 89, in combine_input_json_with_info' in msg:
                errors.append((addr, 'old'))
            elif 'does not support solc versions <0.4.11' in msg:
                errors.append((addr, 'old'))
            elif 'Invalid control character at' in msg:
                errors.append((addr, 'json'))
            elif '\'utf-8\' codec can\'t decode byte 0x94 in position':
                errors.append((addr, 'json'))
            else:
                print(msg)
                break
    return errors

def main(err_path):
    errors = load_error(err_path)
    vyper = 0
    old = 0
    source = 0
    json = 0

    for addr, err in errors:
        if err == 'vyper':
            vyper += 1
        elif err == 'old':
            old += 1
        elif err == 'source':
            source += 1
        elif err == 'version':
            old += 1
        elif err == 'json':
            json += 1
    print('[*] Vyper: %d' % vyper)
    print('[*] Old compiler: %d' % old)
    print('[*] Source error: %d' % source) # Unknown Exception
    print('[*] Json: %d' % json)

if __name__ == '__main__':
    err_path = sys.argv[1]
    main(err_path)
