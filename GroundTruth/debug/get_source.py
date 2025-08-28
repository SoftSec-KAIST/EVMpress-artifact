import json
import os
import sys
import yaml

#### DO **NOT** directly fix these variables. Use configuration file instead.

source_dir = ''

####

def init(config_path):
    global source_dir

    # Load configuration variables
    with open(config_path) as f:
        config = yaml.load(f, Loader=yaml.FullLoader)
    source_dir = config['source_dir']

def main(config_path, addr):
    init(config_path)
    src_path = os.path.join(source_dir, '%s.json' % addr)
    with open(src_path) as f:
        src = json.loads(f.read())
    src = json.loads(src['SourceCode'])
    with open('./debug.src.log', 'w') as f:
        for src_name, code in src.items():
            print('=== %s ===' % src_name, file=f)
            print(code['content'], file=f)

if __name__ == '__main__':
    config_path = sys.argv[1]
    addr = sys.argv[2]
    main(config_path, addr)
