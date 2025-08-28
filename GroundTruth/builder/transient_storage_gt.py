class TransientStorageGT:
    def __init__(self, cache, resolver, info):
        self.main_src = cache.main_src
        self.main_contract = cache.main_contract
        self.cache = cache
        self.resolver = resolver
        self.info = info
        self.layout = []

    def build(self):
        storage_layout = self.info['contracts'][self.main_src][self.main_contract]['transientStorageLayout']
        storage_gt = []
        variables = storage_layout['storage']
        types = storage_layout['types']
        for variable in variables:
            var_info = self.build_variable_info(types, variable)
            storage_gt.append(var_info)
        storage_gt.sort(key=self.get_position)
        self.layout = storage_gt

    def build_variable_info(self, types, variable):
        name = variable['label']
        slot = int(variable['slot'])
        offset = variable['offset']
        var_info = self.build_type_info(variable)
        var_info['name'] = name
        var_info['slot'] = slot
        var_info['offset'] = offset
        return var_info

    def build_type_info(self, variable):
        _, ast = self.cache.storage[variable['astId']]
        ty = ast['typeName']
        ty_info = self.resolver.resolve(ty)
        return ty_info

    def get_position(self, variable_info):
        return variable_info['slot'], variable_info['offset']
