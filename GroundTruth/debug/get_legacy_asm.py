import json
import os
import sys
import yaml

#### DO **NOT** directly fix these variables. Use configuration file instead.

compile_dir = ''

####

def init(config_path):
    global compile_dir

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    compile_dir = config['compile_dir']

def main(config_path, addr):
    init(config_path)
    compile_path = os.path.join(compile_dir, '%s-out.json' % addr)
    with open(compile_path) as f:
        info = json.loads(f.read())
    contract_info = info['contracts']
    with open('./debug.legacyasm.log', 'w') as f:
        for src_name, src_info in contract_info.items():
            for con_name, con_info in src_info.items():
                evm_info = con_info['evm']
                assembly = evm_info['legacyAssembly']
                if assembly is None:
                    continue
                code = assembly['.code']
                data = assembly['.data']
                print('=== %s ===' % src_name, file=f)
                print(' ----> %s <----' % con_name, file=f)
                print('  [*] code', file=f)
                for asm in code:
                    print('%s' % asm, file=f)
                for num in data:
                    print('  [*] data[%s]' % num, file=f)
                    for sec in data[num]:
                        if sec == '.auxdata':
                            print('   [-] %s' % sec, file=f)
                            print(data[num][sec], file=f)
                        elif sec == '.code':
                            print('   [-] %s' % sec, file=f)
                            for asm in data[num][sec]:
                                print('%s' % asm, file=f)

if __name__ == '__main__':
    config_path = sys.argv[1]
    addr = sys.argv[2]
    main(config_path, addr)
