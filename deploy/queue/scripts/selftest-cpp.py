#!/usr/bin/env python3
"""Autoteste do runner C++ nativo após a instalação (sem dados de alunos)."""
from pathlib import Path
import json
import os
import shutil
import time

from cpp_runner import ROOT, BACKEND, judge

os.umask(0o077)
(ROOT/'reports').mkdir(mode=0o700, exist_ok=True)
base = ROOT/'selftest'
shutil.rmtree(base, ignore_errors=True)
problem = base/'problem'
for child in ['in', 'out']:
    (problem/child).mkdir(mode=0o700, parents=True)
(problem/'in/input1.txt').write_text('2 3\n')
(problem/'out/output1.txt').write_text('5\n')
cases = {
    'accepted': ('#include <iostream>\nint main(){int a,b;std::cin>>a>>b;std::cout<<a+b<<"\\n";}\n', 10000),
    'wrong': ('#include <iostream>\nint main(){std::cout<<42;}\n', 0),
    'no_network': ('#include <sys/socket.h>\n#include <arpa/inet.h>\n#include <unistd.h>\n#include <iostream>\n'
                   'int main(){int s=socket(AF_INET,SOCK_STREAM,0);sockaddr_in a{};a.sin_family=AF_INET;'
                   'a.sin_port=htons(443);inet_pton(AF_INET,"1.1.1.1",&a.sin_addr);'
                   'std::cin.ignore(9);std::cout<<(connect(s,(sockaddr*)&a,sizeof(a))==0?0:5);close(s);}\n', 10000),
}
(problem/'out/output1.txt').write_text('5\n')
report = {'backend': BACKEND, 'cases': {}}
for name, (code, expected) in cases.items():
    source = base/(name+'.cpp')
    source.write_text(code)
    started = time.monotonic()
    result = judge(source, problem, seconds=1, output_bytes=8192)
    report['cases'][name] = {'passed': result.get('pre_score') == expected,
                             'status': result['status'], 'seconds': round(time.monotonic()-started, 3)}
# Registra a falha do primeiro caso e aceita o caso seguinte da mesma submissão.
(problem/'in/input2.txt').write_text('3\n')
(problem/'out/output2.txt').write_text('5\n')
failures = {
    'timeout_then_accept': ('for (;;) {}', 'Time Limit Exceeded'),
    'runtime_error_then_accept': ('std::abort();', 'Runtime Error'),
    'output_limit_then_accept': ("for (;;) std::putchar('x');", 'Output Size Limit Exceeded'),
}
for name, (action, expected_status) in failures.items():
    source = base/(name+'.cpp')
    source.write_text(
        '#include <cstdio>\n#include <cstdlib>\n'
        f"int main() {{ if (std::getchar() == '2') {{ {action} }} std::puts(\"5\"); }}\n"
    )
    started = time.monotonic()
    result = judge(source, problem, seconds=0.5, output_bytes=8192)
    statuses = [test['status'] for test in result['tests']]
    report['cases'][name] = {
        'passed': (result['status'] == 'SCORE' and result['pre_score'] == 5000
                   and statuses == [expected_status, 'ACCEPT']
                   and expected_status in result['log']),
        'status': result['status'],
        'tests': statuses,
        'seconds': round(time.monotonic()-started, 3),
    }
# Professor injeta main.cpp + teste; aluno envia só a função (exercícios da aula).
injected = base/'problem_inject'
for child in ['in', 'out', 'inject']:
    (injected/child).mkdir(mode=0o700, parents=True)
(injected/'in/input1.txt').write_text('\n')
(injected/'out/output1.txt').write_text('8\n')
(injected/'inject/potencia.h').write_text('int potencia(int base, int exp);\n')
(injected/'inject/main.cpp').write_text('#include <iostream>\n#include "potencia.h"\nvoid teste();\nint main(){teste();}\n')
(injected/'inject/Teste.cpp').write_text('#include <iostream>\n#include "potencia.h"\nvoid teste(){std::cout<<potencia(2,3)<<"\\n";}\n')
source = base/'Aluno.cpp'
source.write_text('#include "potencia.h"\nint potencia(int b,int e){int r=1;while(e-->0)r*=b;return r;}\n')
started = time.monotonic()
result = judge(source, injected, seconds=1, output_bytes=8192)
report['cases']['inject_main'] = {'passed': result.get('pre_score') == 10000, 'status': result['status'],
                                  'seconds': round(time.monotonic()-started, 3)}
shutil.rmtree(base, ignore_errors=True)
print(json.dumps(report))
assert BACKEND == 'native' and all(c['passed'] for c in report['cases'].values()), report
