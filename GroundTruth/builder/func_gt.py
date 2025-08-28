from type_printer import print_type

class FuncGT:
    def __init__(self, ast_map, bin_map):
        self.main_src = bin_map.main_src
        self.main_contract = bin_map.main_contract
        self.ast_map = ast_map
        self.bin_map = bin_map
        self.gt = {}

        self.build()

    def build(self):
        for rel_src in self.bin_map.sources:
            # Build regular functions
            if rel_src in self.ast_map.map:
                for rel_contract, ast_info in self.ast_map.map[rel_src].items():
                    for (func_name, _), func_info in ast_info.items():
                        gt = self.build_function(func_name, func_info, self.bin_map.map)
                        if gt is not None:
                            offset = min(gt['offsets'])
                            self.gt[offset] = gt
            # Build yul functions
            elif rel_src in self.ast_map.yul:
                for (func_name, _), func_info in self.ast_map.yul[rel_src].items():
                    gt = self.build_yul_function(func_name, func_info, self.bin_map.map)
                    if gt is not None:
                        offset = min(gt['offsets'])
                        self.gt[offset] = gt
            # Build codegen functions
            elif rel_src in self.ast_map.codegen:
                for (func_name, _), func_info in self.ast_map.codegen[rel_src].items():
                    gt = self.build_codegen_function(func_name, func_info, self.bin_map.map)
                    if gt is not None:
                        offset = min(gt['offsets'])
                        self.gt[offset] = gt

    def build_function(self, func_name, func_info, bin_info):
        addrs = self.build_addrs(func_info, bin_info)
        if len(addrs) == 0:
            return None
        tokens = func_info['range'].split(':')
        params = list(map(print_type, func_info['params']))
        rets = list(map(print_type, func_info['rets']))
        start = int(tokens[0])
        end = start + int(tokens[1])
        gt = {
                'isYul': False,
                'isCodegen': False,
                'offsets': addrs,
                'fileName': self.main_src,
                'contractName': self.main_contract,
                'funcName': func_name,
                'params': func_info['params'],
                'returnType': func_info['rets'],
                'isConstructor': func_info['isConstructor'],
                'visibility': func_info['visibility'],
                'isFallback': func_info['isFallback'],
                'isStorage': func_info['isStorage'],
                'start': start,
                'end': end,
        }
        return gt

    def build_yul_function(self, func_name, func_info, bin_info):
        addrs = self.build_addrs(func_info, bin_info)
        if len(addrs) == 0:
            return None
        tokens = func_info['range'].split(':')
        start = int(tokens[0])
        end = start + int(tokens[1])
        gt = {
                'isYul': True,
                'isCodegen': False,
                'funcName': func_name,
                'offsets': addrs,
                'start': start,
                'end': end,
        }
        return gt

    def build_codegen_function(self, func_name, func_info, bin_info):
        addrs = self.build_addrs(func_info, bin_info)
        if len(addrs) == 0:
            return None
        tokens = func_info['range'].split(':')
        start = int(tokens[0])
        end = start + int(tokens[1])
        gt = {
                'isYul': True,
                'isCodegen': True,
                'funcName': func_name,
                'offsets': addrs,
                'start': start,
                'end': end,
        }
        return gt

    def build_addrs(self, func_info, bin_info):
        tokens = func_info['range'].split(':')
        s = int(tokens[0])
        l = int(tokens[1])
        f = int(tokens[2])
        addrs = []
        for addr, src_range in bin_info.items():
            bs, bl, bf = src_range
            if f != bf:
                continue
            if s == bs and bs + bl == s + l: # Exact match. We may loosen this condition to collect all basic blocks
                addrs.append(addr)
        return addrs
