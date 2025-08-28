class TypeResolver:
    def __init__(self, cache):
        self.cache = cache

    # For a given type-related AST, we normalize the type
    def resolve(self, ty):
        if ty['nodeType'] == 'ElementaryTypeName':
            return self.resolve_ElementaryType(ty)
        elif ty['nodeType'] == 'UserDefinedTypeName':
            return self.resolve_UserDefinedType(ty)
        elif ty['nodeType'] == 'Mapping':
            return self.resolve_Mapping(ty)
        elif ty['nodeType'] == 'ArrayTypeName':
            return self.resolve_ArrayType(ty)
        elif ty['nodeType'] == 'FunctionTypeName':
            return self.resolve_FunctionType(ty)
        else:
            raise Exception('Unhandled:', ty['nodeType'])

    def postprocess_type_name(self, ty_str):
        if ty_str == 'address payable':
            ty_str = 'address'
        elif ty_str == 'string storage pointer':
            ty_str = 'string'
        elif ty_str == 'bytes storage pointer':
            ty_str = 'bytes'
        return ty_str

    def resolve_ElementaryType(self, ty):
        ty_str = ty['typeDescriptions']['typeString']
        ty_str = self.postprocess_type_name(ty_str)
        return {'kind': 'primitive', 'type': ty_str}

    def resolve_UserDefinedType(self, ty):
        ref = ty['referencedDeclaration']
        _, ast = self.cache.storage[ref]
        if ast['nodeType'] == 'ContractDefinition': # Contract
            return {'kind': 'primitive', 'type': 'contract'}
        elif ast['nodeType'] == 'StructDefinition': # Struct
            members = []
            for member in ast['members']: # member['nodeType'] == 'VariableDeclaration'
                members.append(self.resolve(member['typeName']))
            return {'kind': 'struct', 'members': members}
        elif ast['nodeType'] == 'EnumDefinition': # Enum
            return {'kind': 'enum'}
        elif ast['nodeType'] == 'UserDefinedValueTypeDefinition':
            return self.resolve(ast['underlyingType'])
        else:
            raise Exception('Unhandled', ast['nodeType'])

    def resolve_Mapping(self, ty):
        key_ty = self.resolve(ty['keyType'])
        value_ty = self.resolve(ty['valueType'])
        return {'kind': 'mapping', 'key': key_ty, 'value': value_ty}

    def resolve_ArrayType(self, ty):
        base_ty = self.resolve(ty['baseType'])
        length = self.resolve_array_length(ty)
        return {'kind': 'array', 'base': base_ty, 'length': length} # length 0 if dynamic arrays otherwise static arrays

    def resolve_FunctionType(self, ty):
        return {'kind': 'function'}

    def resolve_array_length(self, ty):
        if 'length' not in ty:
            return 0
        else:
            if ty['length'] is None:
                return 0
            else:
                return self.evaluate_length(ty['length'])

    def evaluate_length(self, ast):
        if ast['nodeType'] == 'Literal': # Literal
            if ast['value'].startswith('0x'):
                return int(ast['value'], 16)
            elif 'e' in ast['value']:
                return int(float(ast['value']))
            else:
                return int(ast['value'])
        elif ast['nodeType'] == 'Identifier': # Identifier
            ref = ast['referencedDeclaration']
            _, ref_ast = self.cache.storage[ref]
            val = ref_ast['value']
            return self.evaluate_length(val)
        elif ast['nodeType'] == 'BinaryOperation': # BinaryOperation
            op = ast['operator']
            lv = self.evaluate_length(ast['leftExpression'])
            rv = self.evaluate_length(ast['rightExpression'])
            return self.evaluate_binop(op, lv, rv)
        elif ast['nodeType'] == 'TupleExpression': # TupleExpression: solidity treats (2^32 - 1) as a tuple
            return self.evaluate_length(ast['components'][0])
        else:
            raise Exception('Unhandled', ast['nodeType'])

    def evaluate_binop(self, op, l, r):
        if op == '+':
            return l + r
        elif op == '-':
            return l - r
        elif op == '*':
            return l * r
        elif op == '/':
            return l / r
        elif op == '%':
            return l % r
        elif op == '**':
            return l ** r
        elif op == '<<':
            return l << r
        elif op == '>>':
            return l >> r
        elif op == '&':
            return l & r
        elif op == '|':
            return l | r
        elif op == '^':
            return l ^ r
        else:
            raise Exception('Unknown operator', op)
