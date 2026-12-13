"""A future-dated first estimate must stop the simulator before its first choice."""
from motion_run import *
import tempfile, resource

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        base=Path(work)
        trace=base/'future.csv'
        trace.write_text('3.16,3.1601,3.141875,-7,-1.75,5,0\n')
        args=[str(sim.EXE),'--input='+str(H/'input'),'--output='+str(base/'out'),'--brief=1',
              '--totalFrames=65536','--run=111','--extraLossDb=8','--dataBudgetBytes=150000000',
              *sim.P['T7'],'--motionFile='+str(trace)]
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        p=subprocess.run(args,cwd=base,env=dict(os.environ,LD_LIBRARY_PATH=sim.LIBS),stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        assert p.returncode!=0 and b'premature or nonmonotone estimate' in p.stdout,p.stdout[-500:]
        print('PASS: report 0.1 ms too early rejected')
