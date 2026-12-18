import os,sys,subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
os.environ['PATH']=str(Path(sys.executable).parent)+os.pathsep+os.environ['PATH']
subprocess.run(['cmake','-S','.','-B','build','-G','Ninja','-DCMAKE_BUILD_TYPE=Release',
                '-DPython3_EXECUTABLE='+sys.executable],check=True)
subprocess.run(['cmake','--build','build'],check=True)
