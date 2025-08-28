class SlotInferrer:
    def __init__(self):
        pass

    def infer(self, ty_info, cur_pos):
        if ty_info['kind'] == 'primitive':
            return self.infer_primitive(ty_info, cur_pos)
        elif ty_info['kind'] == 'mapping':
            return self.infer_mapping(ty_info, cur_pos)
        elif ty_info['kind'] == 'array':
            return self.infer_array(ty_info, cur_pos)
        elif ty_info['kind'] == 'struct':
            return self.infer_struct(ty_info, cur_pos)
        elif ty_info['kind'] == 'enum':
            return self.infer_enum(ty_info, cur_pos)
        elif ty_info['kind'] == 'function':
            return self.infer_function(ty_info, cur_pos)
        else:
            raise Exception('Unhandled', ty_info)

    def compute(self, cur_pos, size, compaction):
        start_pos = self.get_start_pos(cur_pos, size, compaction)
        end_pos = self.advance_pos(start_pos, size)
        return start_pos, end_pos

    def get_start_pos(self, cur_pos, size, compaction):
        if compaction:
            slot, off = cur_pos
            if off + size > 32:
                return slot + 1, 0
            else:
                return cur_pos
        else:
            slot, off = cur_pos
            if off != 0:
                return slot + 1, 0
            else:
                return cur_pos

    def get_new_slot(self, pos):
        slot, off = pos
        if off == 0:
            return pos
        else:
            return slot + 1, 0

    def advance_pos(self, start_pos, size):
        slot, off = start_pos
        return slot, off + size

    def infer_primitive(self, ty_info, cur_pos):
        if ty_info['type'] == 'address':
            return self.compute(cur_pos, 20, True)
        elif ty_info['type'] == 'contract':
            return self.compute(cur_pos, 20, True)
        elif ty_info['type'] == 'bool':
            return self.compute(cur_pos, 1, True)
        # FIXME
        elif ty_info['type'] == 'string':
            return self.compute(cur_pos, 32, False)
        elif ty_info['type'].startswith('uint'):
            size = int(ty_info['type'].split('uint')[1]) // 8
            return self.compute(cur_pos, size, True)
        elif ty_info['type'].startswith('int'):
            size = int(ty_info['type'].split('int')[1]) // 8
            return self.compute(cur_pos, size, True)
        elif ty_info['type'] == 'bytes':
            return self.compute(cur_pos, 32, False)
        elif ty_info['type'].startswith('bytes'):
            size = int(ty_info['type'].split('bytes')[1])
            return self.compute(cur_pos, size, True)
        else:
            raise Exception('Unhandled', ty_info)

    def infer_mapping(self, ty_info, cur_pos):
        return self.compute(cur_pos, 32, False)

    def infer_array(self, ty_info, cur_pos):
        if ty_info['length'] == 0:
            return self.compute(cur_pos, 32, False)
        else:
            cur_pos = self.get_new_slot(cur_pos)
            start_pos = cur_pos
            cur_pos = self.apply_multiple(ty_info['base'], start_pos, ty_info['length'])
            # Instead of iterating array elements, calculate the entire size of array
            # because of the very large-sized arrays
            end_pos = self.get_new_slot(cur_pos)
            return start_pos, end_pos

    def apply_multiple(self, base_ty, start_pos, n):
        virtual_start = 0, 0
        _, (virtual_slot, virtual_off) = self.infer(base_ty, virtual_start)
        if virtual_slot == 0:
            num_elems_in_slot = 32 // virtual_off
            q = n // num_elems_in_slot
            r = n % num_elems_in_slot
            if r == 0:
                start_slot, start_off = start_pos
                return start_slot + q, 0
            else:
                start_slot, start_off = start_pos
                return start_slot + q + 1, 0
        else:
            if virtual_off == 0:
                start_slot, start_off = start_pos
                return start_slot + virtual_slot * n, 0
            else:
                start_slot, start_off = start_pos
                return (start_slot + (virtual_slot + 1) * n), 0

    def infer_struct(self, ty_info, cur_pos):
        cur_pos = self.get_new_slot(cur_pos)
        start_pos = cur_pos
        for i, member in enumerate(ty_info['members']):
            _, cur_pos = self.infer(member, cur_pos)
        end_pos = self.get_new_slot(cur_pos)
        return start_pos, end_pos

    def infer_enum(self, ty_info, cur_pos):
        return self.compute(cur_pos, 1, True)

    def infer_function(self, ty_info, cur_pos):
        return self.compute(cur_pos, 32, False)
