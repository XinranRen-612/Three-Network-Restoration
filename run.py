"""Run the complete published case, including independent log checks."""
import subprocess
import sys
from pathlib import Path

if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions must be enabled.')
    for step in ['network','experiment','sweep','verify','plot']:
        print('Running',step,flush=True)
        subprocess.run([sys.executable,step+'.py'],cwd=Path(__file__).resolve().parent,check=True)
