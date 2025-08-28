def print_type(ty):
    if ty['kind'] == 'primitive':
        return ty['type']
    elif ty['kind'] == 'struct':
        members = list(map(print_type, ty['members']))
        return '(%s)' % ','.join(members)
    elif ty['kind'] == 'enum':
        return 'enum'
    elif ty['kind'] == 'mapping':
        key_ty = print_type(ty['key'])
        value_ty = print_type(ty['value'])
        return 'mapping(%s => %s)' % (key_ty, value_ty)
    elif ty['kind'] == 'array':
        base_ty = print_type(ty['base'])
        if ty['length'] == 0:
            return '%s[]' % base_ty
        else:
            return '%s[%d]' % (base_ty, ty['length'])
    elif ty['kind'] == 'function':
        return 'function'
    else:
        raise Exception('Unhandled', ty['kind'])
