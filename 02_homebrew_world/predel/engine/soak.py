"""Offline cross-process save/replay exercise. Never touches campaign files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import predel as p
from test_predel import active,run

def stage(path,n):
    base=json.loads(path.read_text())
    s=p.resume(base,p.export_save(base))
    for j in range(50):
        i=n*50+j
        effects=[dict(op="advance",ticks=600),dict(op="exchange"),dict(op="check",skill="Расследование",dc=15),
                 dict(op="credits",delta=1 if i%2==0 else -1),dict(op="scene",summary=str(i))]
        if i%10==0: effects.append(dict(op="journal",summary=str(i)))
        s=run(s,*effects,id=str(i))
    r=p.play(s,s["revision"]-1,str(i),effects)
    assert r["replayed"] and r["state"]==s
    path.write_text(p.checkpoint(base,s,json.loads(path.read_text())))

if __name__=="__main__":
    if len(sys.argv)>1:
        stage(Path(sys.argv[1]),int(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"test.json"
            path.write_text(json.dumps(active()))
            for n in range(20):
                subprocess.run([sys.executable,__file__,str(path),str(n)],check=True)
            s=p.resume(json.loads(path.read_text()))
            assert (s["tick"],s["credits"],s["exchanges"],s["revision"],len(s["journal"]),s["scene"])==(600000,200,1000,1001,100,"999")
            print("PASS 20 processes, 1000 transactions, 20 retries",path.stat().st_size,"bytes")
