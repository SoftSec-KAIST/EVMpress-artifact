import glob


num_errors = 0

errors = {}

def add_error(reason):
    if reason not in errors:
        errors[reason] = 0
    errors[reason] += 1

pathes = glob.glob('./output/*.txt')

for path in pathes:
    with open(path) as f:
        t = f.read()

    if t.startswith('Error:'):
        num_errors += 1

        reason = t[len('Error:'):].strip()
        add_error(reason)


print(f'Number of files: {len(pathes)}')
print(f'Number of errors: {num_errors}')
print(f'percentage of errors: {num_errors / len(pathes) * 100:.2f}%')
print('Errors:')
for reason, count in errors.items():
    print(f'  {reason}: {count}')
