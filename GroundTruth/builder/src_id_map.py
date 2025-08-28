import json

class SourceIdMap:
    def __init__(self, srcs, info, main_contract):
        self.main_src = ''
        self.main_contract = main_contract
        self.map = {}

        self.find_main_src(info['contracts'])
        self.build(srcs, info)

    def find_main_src(self, info):
        for src_name, src_info in info.items():
            for contract_name, contract_info in src_info.items():
                if contract_name == self.main_contract:
                    self.main_src = src_name
                    return

    def build(self, srcs, info):
        self.build_sources(srcs, info['sources'])
        contracts = info['contracts']
        main_contract = contracts[self.main_src][self.main_contract]
        self.build_yul(main_contract)

    def build_sources(self, source_code, srcs):
        wo_json = False
        if source_code['SourceCode'].startswith('{{'):
            source_code = json.loads(source_code['SourceCode'][1:-1])
            source_code = source_code['sources']
        elif source_code['SourceCode'].startswith('{'):
            source_code = json.loads(source_code['SourceCode'])
        else:
            source_code = source_code['SourceCode']
            wo_json = True
        for src_name, src_info in srcs.items():
            src_id = src_info['id']
            if wo_json:
                self.map[src_id] = src_name, source_code
            else:
                self.map[src_id] = src_name, source_code[src_name]['content']

    def build_yul(self, main_contract):
        evm_info = main_contract['evm']
        bytecode_info = evm_info['deployedBytecode']
        if 'generatedSources' in bytecode_info:
            gen_srcs = bytecode_info['generatedSources']
            for src in gen_srcs:
                src_id = src['id']
                src_name = src['name']
                self.map[src_id] = src_name, ''
