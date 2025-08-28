import copy

class StorageGT:
    def __init__(self, cache, src_id_map, resolver, inferrer):
        self.main_src = cache.main_src
        self.main_contract = cache.main_contract
        self.cache = cache
        self.src_id_map = src_id_map
        self.resolver = resolver
        self.inferrer = inferrer
        self.local_layout = {}
        self.layout = []

        self.build()

    def build(self):
        self.build_local()
        self.build_global()
        self.assign_slot()
        self.clean_up()

    def build_local(self):
        for src_name, ast in self.cache.source_units.items():
            if src_name not in self.local_layout:
                self.local_layout[src_name] = {}
            for node in ast['nodes']:
                if node['nodeType'] == 'ContractDefinition':
                    variables = self.analyze_contract(node)
                    self.local_layout[src_name][node['name']] = variables

    def analyze_contract(self, ast):
        variables = []
        for node in ast['nodes']:
            if node['nodeType'] == 'VariableDeclaration':
                if node['constant']:
                    continue
                if 'mutability' in node:
                    if node['mutability'] == 'immutable':
                        continue
                else:
                    # When the compiler makes a mistake about the mutability property
                    s, l, f = node['src'].split(':')
                    _, source = self.src_id_map.map[int(f)]
                    s = int(s)
                    l = int(l)
                    if ' immutable ' in source[s:s+l]:
                        continue
                var_info = self.analyze_variable(ast['name'], node)
                variables.append(var_info)
        return variables

    def analyze_variable(self, contract_name, ast):
        name = ast['name']
        ty_info = self.resolver.resolve(ast['typeName'])
        ty_info['name'] = name
        ty_info['contract'] = contract_name
        return ty_info

    def build_global(self):
        for (src, ast_id), order in self.cache.c3_ordering.items():
            _, ast = self.cache.storage[ast_id]
            if src != self.main_src or ast['name'] != self.main_contract:
                continue
            variables = self.build_contract_global(order[::-1], src, ast)
            self.layout = variables

    def build_contract_global(self, order, src_name, ast):
        variables = []
        for src, ast_id in order:
            _, base = self.cache.storage[ast_id]
            vars = copy.deepcopy(self.local_layout[src][base['name']])
            for variable in vars:
                if variable not in variables:
                    variables.append(variable)
        return variables

    def assign_slot(self):
        slot = 0
        off = 0
        for var_info in self.layout:
            slot, off = self.assign(var_info, slot, off)

    def assign(self, var_info, slot, off):
        start_pos, end_pos = self.inferrer.infer(var_info, (slot, off))
        start_slot, start_off = start_pos
        var_info['slot'] = start_slot
        var_info['offset'] = start_off
        return end_pos

    def clean_up(self):
        for var_info in self.layout:
            del var_info['contract']
