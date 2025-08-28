class ASTMap:
    def __init__(self, cache, resolver):
        self.cache = cache
        self.resolver = resolver
        self.map = {}
        self.yul = {}
        self.codegen = {}

        self.build()

    def build(self):
        for src_name, ast in self.cache.source_units.items():
            self.map[src_name] = {}
            for node in ast['nodes']:
                # Build functions defined within a contract
                if node['nodeType'] == 'ContractDefinition':
                    self.build_contract(src_name, node)
                # There are functions do not belong to any contracts
                elif node['nodeType'] == 'FunctionDefinition':
                    if '' not in self.map[src_name]:
                        self.map[src_name][''] = {}
                    self.build_function(src_name, '', node)
        # Yul functions
        for func_name, (src_name, node) in self.cache.yul.items():
            if src_name not in self.yul:
                self.yul[src_name] = {}
            self.build_yul_function(src_name, node)
        # codegen functions
        for func_name, (src_name, loc) in self.cache.codegen.items():
            if src_name not in self.codegen:
                self.codegen[src_name] = {}
            self.build_codegen_function(func_name, src_name, loc)

    def build_contract(self, src_name, ast):
        contract_name = ast['name']
        self.map[src_name][contract_name] = {}
        for node in ast['nodes']:
            if node['nodeType'] == 'FunctionDefinition':
                self.build_function(src_name, contract_name, node)
            elif node['nodeType'] == 'VariableDeclaration':
                self.build_getter_function(src_name, contract_name, node)

    def build_function(self, src_name, contract_name, ast):
        name = ast['name']
        src_range = ast['src']
        params = self.build_variables(ast['parameters'])
        rets = self.build_variables(ast['returnParameters'])
        if 'isConstructor' not in ast:
            is_constructor = False
        else:
            is_constructor = ast['isConstructor']
        visibility = ast['visibility']
        if name == '': # Fallback does not have its name.
            is_fallback = True
        else:
            is_fallback = False
        is_storage = False
        func_info = {
            'range': src_range,
            'params': params,
            'rets': rets,
            'isConstructor': is_constructor,
            'visibility': visibility,
            'isFallback': is_fallback,
            'isStorage': is_storage,
        }
        self.map[src_name][contract_name][(name, src_range)] = func_info

    # solc generates a getter function for a public storage variable to
    # allow users to check the value of the variable.
    # We can classify the getter function into two categories:
    # 1. Array: in this case, the getter function has indices as parameters.
    # 2. Mapping: in this case, the getter function has multiple keys as
    # parameter.
    # 3. Struct: in this case, the getter function has no parameters and the
    # return type excludes the mapping types in the struct.
    # 4. Primitive: in this case, the getter function has no parameters.
    def build_getter_function(self, src_name, contract_name, ast):
        if ast['visibility'] == 'public':
            name = ast['name']
            src_range = ast['src']
            params = []
            rets = [self.resolver.resolve(ast['typeName'])]
            is_constructor = False
            visibility = ast['visibility']
            is_fallback = False
            is_storage = True
            func_info = {
                'range': src_range,
                'params': params,
                'rets': rets,
                'isConstructor': is_constructor,
                'visibility': visibility,
                'isFallback': is_fallback,
                'isStorage': is_storage,
            }
            self.map[src_name][contract_name][(name, src_range)] = func_info

    def build_yul_function(self, src_name, ast):
        name = ast['name']
        src_range = ast['src']
        func_info = {
            'range': src_range,
        }
        self.yul[src_name][(name, src_range)] = func_info

    def build_codegen_function(self, func_name, src_name, src_range):
        func_info = {
            'range': src_range,
        }
        self.codegen[src_name][(func_name, src_range)] = func_info

    def build_variables(self, ast):
        tys = []
        for var in ast['parameters']:
            ty_info = self.resolver.resolve(var['typeName'])
            tys.append(ty_info)
        return tys
