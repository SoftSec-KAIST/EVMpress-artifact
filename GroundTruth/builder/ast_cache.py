import copy

class ASTCache:
    def __init__(self, info, main_contract):
        self.main_src = ''
        self.main_contract = main_contract
        self.storage = {}
        self.source_units = {}
        self.yul = {}
        self.yul_blocks = {}
        self.codegen = {}
        self.c3_ordering = {}

        self.find_main_src(info['contracts'])
        self.build(info)

    def find_main_src(self, info):
        for src_name, src_info in info.items():
            for contract_name, contract_info in src_info.items():
                if contract_name == self.main_contract:
                    self.main_src = src_name
                    return

    def build(self, info):
        self.build_regular_ast(info['sources'])
        self.build_yul_ast(info['contracts'])
        self.build_codegen(info)
        self.build_c3_linearization()

    def build_regular_ast(self, srcs):
        for src_name, src_info in srcs.items():
            if 'ast' in src_info:
                ast = src_info['ast']
                self.cache_ast(src_name, ast)
            else:
                raise Exception('No AST')

    def build_yul_ast(self, contracts):
        main_contract = contracts[self.main_src][self.main_contract]
        evm_info = main_contract['evm']
        bytecode_info = evm_info['deployedBytecode']
        if 'generatedSources' in bytecode_info:
            gen_srcs = bytecode_info['generatedSources']
            for src in gen_srcs:
                name = src['name']
                ast = src['ast']
                self.cache_yul_ast(name, ast)

    def build_codegen(self, info):
        if 'codegen' in info:
            self.parse_and_cache_codegen(info['codegen'])

    ### primitive operations for caching AST

    def cache(self, src_name, ast):
        assert ast['id'] not in self.storage
        self.storage[ast['id']] = src_name, ast

    def yul_cache(self, src_name, ast):
        assert ast['name'] not in self.yul
        self.yul[ast['name']] = src_name, ast

    ### Build contract order based on C3-linearlization

    def init_node(self, edges, node):
        if node not in edges:
            edges[node] = []

    def build_contract_graph(self):
        edges = {}
        for src_name, ast in self.source_units.items():
            for node in ast['nodes']:
                # iterate only contract definitions
                if node['nodeType'] == 'ContractDefinition':
                    dst_node = src_name, node['id']
                    self.init_node(edges, dst_node)
                    for base_contract in node['baseContracts']:
                        ref = base_contract['baseName']['referencedDeclaration']
                        src, base = self.storage[ref]
                        src_node = src, base['id']
                        self.init_node(edges, src_node) # for sure
                        edges[dst_node].insert(0, src_node)
        return edges

    def init_c3_ordering(self, graph):
        for node in graph:
            self.c3_ordering[node] = None

    def get_unassigned(self):
        unassigned = None
        for node, ordering in self.c3_ordering.items():
            if ordering is None:
                unassigned = node
                break
        return unassigned

    def prepare_ingradients(self, graph, node):
        ingrads = []
        for dst in graph[node]:
            if self.c3_ordering[dst] is None:
                self.assign(graph, dst) # Need to be proceeded
            ingrads.append(copy.deepcopy(self.c3_ordering[dst])) # deep copy
        ingrads.append(copy.deepcopy(graph[node])) # deep copy
        return ingrads

    def check_selection(self, ingrads, selection):
        for ingrad in ingrads:
            if selection in ingrad and selection != ingrad[0]:
                return False
        return True

    def make_selection(self, ingrads):
        selection = None
        for ingrad in ingrads:
            if len(ingrad) == 0:
                continue
            selection = ingrad[0]
            if self.check_selection(ingrads, selection):
                break
        return selection

    def assign(self, graph, node):
        ingrads = self.prepare_ingradients(graph, node)
        order = [node]
        while True:
            selection = self.make_selection(ingrads)
            if selection is None:
                break
            order.append(selection)
            for ingrad in ingrads:
                if selection in ingrad:
                    ingrad.remove(selection)
        self.c3_ordering[node] = order

    def build_c3_linearization(self):
        graph = self.build_contract_graph()
        self.init_c3_ordering(graph)
        while True:
            start_node = self.get_unassigned()
            if start_node is None: # every node is assigned
                break
            self.assign(graph, start_node)

    ### Traverse ASTs and cache ASTs by their ids

    def cache_ast(self, src_name, ast):
        self.cache_SourceUnit(src_name, ast)

    def cache_SourceUnit(self, src_name, ast):
        self.source_units[src_name] = ast
        self.cache(src_name, ast)
        for node in ast['nodes']:
            if node['nodeType'] == 'PragmaDirective':
                pass
            elif node['nodeType'] == 'ContractDefinition':
                self.cache_ContractDefinition(src_name, node)
            elif node['nodeType'] == 'ImportDirective':
                pass
            elif node['nodeType'] == 'FunctionDefinition':
                self.cache_FunctionDefinition(src_name, node)
            elif node['nodeType'] == 'StructDefinition':
                self.cache_StructDefinition(src_name, node)
            elif node['nodeType'] == 'EnumDefinition':
                self.cache_EnumDefinition(src_name, node)
            elif node['nodeType'] == 'ErrorDefinition':
                pass
            elif node['nodeType'] == 'VariableDeclaration':
                self.cache_VariableDeclaration(src_name, node)
            elif node['nodeType'] == 'UserDefinedValueTypeDefinition':
                self.cache_UserDefinedValueTypeDefinition(src_name, node)
            elif node['nodeType'] == 'UsingForDirective':
                pass
            elif node['nodeType'] == 'EventDefinition':
                pass
            else:
                raise Exception('Unhandled ' + node['nodeType'])

    def cache_ContractDefinition(self, src_name, ast):
        self.cache(src_name, ast)
        for node in ast['nodes']:
            if node['nodeType'] == 'FunctionDefinition':
                self.cache_FunctionDefinition(src_name, node)
            elif node['nodeType'] == 'ModifierDefinition':
                pass
            elif node['nodeType'] == 'VariableDeclaration':
                self.cache_VariableDeclaration(src_name, node)
            elif node['nodeType'] == 'StructDefinition':
                self.cache_StructDefinition(src_name, node)
            elif node['nodeType'] == 'EventDefinition':
                pass
            elif node['nodeType'] == 'EnumDefinition':
                self.cache_EnumDefinition(src_name, node)
            elif node['nodeType'] == 'UsingForDirective':
                pass # TODO: Do we need to handle this?
            elif node['nodeType'] == 'ErrorDefinition':
                pass
            elif node['nodeType'] == 'UserDefinedValueTypeDefinition':
                self.cache_UserDefinedValueTypeDefinition(src_name, node)
            else:
                raise Exception('Unhandled ' + node['nodeType'])

    def cache_FunctionDefinition(self, src_name, ast):
        self.cache(src_name, ast)
        self.cache_ParameterList(src_name, ast['parameters'])
        self.cache_ParameterList(src_name, ast['returnParameters'])

    def cache_ParameterList(self, src_name, ast):
        self.cache(src_name, ast)
        for param in ast['parameters']:
            if param['nodeType'] == 'VariableDeclaration':
                self.cache_VariableDeclaration(src_name, param)
            else:
                raise Exception('Unhandled ' + param['nodeType'])

    def cache_VariableDeclaration(self, src_name, ast):
        self.cache(src_name, ast)
        ty = ast['typeName']
        if ty['nodeType'] == 'ElementaryTypeName':
            pass # Done
        elif ty['nodeType'] == 'UserDefinedTypeName':
            pass # Done
        elif ty['nodeType'] == 'Mapping':
            pass
        elif ty['nodeType'] == 'ArrayTypeName':
            pass
        elif ty['nodeType'] == 'FunctionTypeName':
            pass
        else:
            raise Exception('Unhandled ' + ty['nodeType'])

    def cache_StructDefinition(self, src_name, ast):
        self.cache(src_name, ast)
        for member in ast['members']:
            if member['nodeType'] == 'VariableDeclaration':
                self.cache_VariableDeclaration(src_name, member)
            else:
                raise Exception('Unhandled ' + member['nodeType'])

    def cache_EnumDefinition(self, src_name, ast):
        self.cache(src_name, ast)

    def cache_UserDefinedValueTypeDefinition(self, src_name, ast):
        self.cache(src_name, ast)

    # Yul-related

    def cache_yul_ast(self, src_name, ast):
        self.cache_yul_YulBlock(src_name, ast)

    def cache_yul_YulBlock(self, src_name, ast):
        self.yul_blocks[src_name] = ast
        for node in ast['statements']:
            if node['nodeType'] == 'YulFunctionDefinition':
                self.cache_yul_YulFunctionDefinition(src_name, node)
            elif node['nodeType'] == 'YulBlock':
                self.cache_yul_YulBlock(src_name, node)
            else:
                raise Exception('Unhandled ' + node['nodeType'])

    def cache_yul_YulFunctionDefinition(self, src_name, ast):
        self.yul_cache(src_name, ast)

    # Parse codegen code to extract function name and cache the
    # information
    def parse_and_cache_codegen(self, codegen):
        for codegen_id, code in codegen.items():
            token, e = codegen_id.rsplit(':', 1)
            e = int(e)
            token, s = token.rsplit(':', 1)
            s = int(s)
            if token == 'None':
                raise Exception('Invalid codegen name')
            src_name, con_name = token.rsplit(':', 1) # XXX: We do not aware this information for codegen matching
            if '(' not in code:
                raise Exception('Invalid codegen code')
            name = code.split()[1].split('(')[0]
            loc = '%d:%d:-1' % (s, e - s)
            self.codegen[(name, loc)] = 'codegen', loc
