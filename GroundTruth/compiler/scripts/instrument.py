import os

# insert the string before the first occurence of the keyword in the file
def insert_before_first(file_path, keyword, to_insert):
  text = open(file_path).read()

  i = text.find(keyword)
  if i == -1:
    print(f'Keyword {keyword} not found in {file_path}')
    exit(-1)

  text = text[:i] + to_insert + text[i:]

  with open(file_path, 'w') as f:
    f.write(text)

def insert_after_first(file_path, keyword, to_insert):
  text = open(file_path).read()

  i = text.find(keyword)
  if i == -1:
    print(f'Keyword {keyword} not found in {file_path}')
    return

  i += len(keyword)
  text = text[:i] + to_insert + text[i:]

  with open(file_path, 'w') as f:
    f.write(text)

def ins_cmake_settings(dir):
  cmake_path = f'{dir}/cmake/EthCompilerSettings.cmake'
  if not os.path.exists(cmake_path):
    return
  # disable /WX to allow warnings
  insert_before_first(cmake_path, 'add_compile_options(-Werror)', '#')
  #insert_before_first(cmake_path, 'add_compile_options(/WX)', '#')

def ins_cmakelist(dir):
  to_insert = '''set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")'''
  cmake_path = f'{dir}/CMakeLists.txt'
  insert_after_first(cmake_path, ')', '\n' + to_insert + '\n')

def ins_compiler_context(dir):
  cpp_path = f'{dir}/libsolidity/codegen/CompilerContext.cpp'
  insert_after_first(cpp_path, 'using namespace std;', 'std::string GlobalString;' + '\n')
  hpp_path = f'{dir}/libsolidity/codegen/CompilerContext.h'
  insert_before_first(hpp_path, 'namespace', 'extern std::string GlobalString;' + '\n')

def ins_multi_use_blah_blah(dir):
  """
  cpp_path = f'{dir}/libsolidity/codegen/MultiUseYulFunctionCollector.cpp'
  if os.path.exists(cpp_path):
    insert_before_first(cpp_path, 'return result;', '''
    if (result != "") {
      GlobalString = result;
    }
    ''' + '\n')
    insert_before_first(cpp_path, 'string MultiUse', '#include <libsolidity/codegen/CompilerContext.h>' + '\n')
  else:
    # old compiler..
    # the function "requestedFunction" may exist in ./libsolidity/codegen/ABIFunctions.cpp
  """
  cpp_path = f'{dir}/libsolidity/codegen/MultiUseYulFunctionCollector.cpp'
  if not os.path.exists(cpp_path):
    cpp_path = f'{dir}/libsolidity/codegen/ABIFunctions.cpp'

  keyword = 'm_requestedFunctions.clear();'
  insert_after_first(cpp_path, '*/', '\n' + '#include <libsolidity/codegen/CompilerContext.h>' + '\n')
  insert_after_first(cpp_path, keyword, '\n' +
  '''
    if (result != "") {
      GlobalString = result;
    }
  ''' + '\n')

def ins_compiler(dir):
  cpp_path = f'{dir}/libsolidity/codegen/Compiler.cpp'
  insert_before_first(cpp_path, 'm_runtimeSub = ', '''
  {
    auto name = _contract.name().c_str();
    cout << name << endl;
    GlobalString = "";
  }
  ''' + '\n')
  insert_before_first(cpp_path, 'm_context.optimise', '''
  {
    cout << "[start]" << endl;
    cout << GlobalString << endl;
    cout << "[end]" << endl;
  }
  ''' + '\n')

def ins_assembly(dir, version):
  cpp_path = f'{dir}/libevmasm/Assembly.cpp'

  text = open(cpp_path).read()

  i = text.find('void Assembly::assemblyStream')
  if i == -1:
    i = text.find('Assembly::streamAsm') # really old versions (e.g. 0.4.11)
  i = text.find('{', i)
  assert i != -1
  major, minor, patch = version[1:].split('.')
  major = int(major)
  minor = int(minor)
  patch = int(patch)
  if (minor == 5 and patch == 0) or (minor <= 4):
    chunk = open('/assets/code_to_insert-old.cpp', 'rt').read()
  else:
    chunk = open('/assets/code_to_insert.cpp', 'rt').read()
  i = i + 1 # skip the '{'
  text = text[:i] + '\n' + chunk + '\n' + text[i:]

  with open(cpp_path, 'w') as f:
    f.write(text)

def ins_CommandLineInterface(dir):
  cpp_path = f'{dir}/solc/CommandLineInterface.cpp'
  text = open(cpp_path).read()

  text = text.replace('if (needsHumanTargetedStdout(m_args))', '')

  with open(cpp_path, 'w') as f:
    f.write(text)

def ins_StandardCompiler(dir):
  cpp_path = f'{dir}/libsolidity/interface/StandardCompiler.cpp'
  insert_before_first(cpp_path, """Json::Value contractData(Json::objectValue);""",
  """
    printf("======= %s =======\\n", contractName.c_str());
  """ + '\n')

import sys
argv = sys.argv

base_dir = argv[1]
version = argv[2]
ins_cmake_settings(base_dir)
#ins_cmakelist(base_dir)
ins_assembly(base_dir, version)
#ins_CommandLineInterface(base_dir)
ins_StandardCompiler(base_dir)

'''
ins_compiler_context(base_dir)
ins_multi_use_blah_blah(base_dir)
ins_compiler(base_dir)
'''
