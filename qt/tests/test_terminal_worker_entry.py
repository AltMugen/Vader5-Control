"""Exercise the same standalone worker entry used by visible terminals.

Does not open a controller or run a native flasher. Works with Windows embedded
Python's restricted ._pth and Linux Python isolated mode.
"""
import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path


class StandaloneWorkerTests(unittest.TestCase):
    def test_isolated_worker_no_args_and_harmless_child_marker(self):
        worker=Path(__file__).resolve().parents[1]/'vader5qt'/'terminal_worker.py'
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);env=dict(os.environ,XDG_RUNTIME_DIR=str(root))
            env.pop('PYTHONPATH',None)
            # Native Windows embedded Python already has a restrictive ._pth;
            # -I reproduces the same missing script-directory path on Linux.
            args=[sys.executable,'-I','-B',str(worker)]
            empty=subprocess.run(args,cwd=root,env=env,capture_output=True,timeout=20)
            self.assertEqual(empty.returncode,2,empty.stderr.decode('utf-8','replace'))
            token='standalone-worker-test';(root/'active.json').write_text(json.dumps({'token':token}))
            child=[sys.executable,'-I','-B','-c','print("safe-staged-worker-marker")']
            bad=subprocess.run([*args,str(root),'wrong',*child],cwd=root,env=env,capture_output=True,timeout=20)
            self.assertEqual(bad.returncode,2);self.assertFalse((root/'done.json').exists())
            result=subprocess.run([*args,str(root),token,*child],cwd=root,env=env,capture_output=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr.decode('utf-8','replace'))
            self.assertEqual(json.loads((root/'done.json').read_text()),{'token':token,'exit_code':0})
            self.assertIn(b'safe-staged-worker-marker',(root/'output.log').read_bytes())

if __name__=='__main__':unittest.main()
