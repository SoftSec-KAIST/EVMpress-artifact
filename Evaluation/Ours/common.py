import os

PROC_DIR = '../../Implementation/EVMpress/EVMpress/'
PROC_PATH = os.path.join('bin', 'Release', 'net9.0', 'EVMpress')
HEX_DIR = '/data5/evm/bytecode_final/'
RES_BASE_DIR = '/data5/jidoc01/EVMpress/ours/'
""" change this per an experiment. """
RES_NAME = '250824/'
""" """
RES_DIR = os.path.join(RES_BASE_DIR, RES_NAME)
GT_DIR = '/data5/evm/gt_func_final_yul_codegen/'
GT_STOR_DIR = '/data5/evm/gt_storage_final/'
TIMEOUT_MIN = 60
TIMEOUT_SEC = TIMEOUT_MIN * 60
TIMID_NUM = 300000

# Uses one worker.
brave_mode = False
# Retries failed contracts.
retry_mode = False
# Uses a certain number of contracts.
timid_mode = False
