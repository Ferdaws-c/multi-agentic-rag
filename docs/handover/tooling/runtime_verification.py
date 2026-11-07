from pathlib import Path
import tempfile,subprocess,time,urllib.request,json,shutil,sys,os
r=Path.cwd();out={}
with tempfile.TemporaryDirectory(prefix='space-startup-audit-') as td:
 t=Path(td)
 for p in r.glob('*.py'):shutil.copy2(p,t/p.name)
 (t/'.streamlit').mkdir();shutil.copy2(r/'.streamlit/config.toml',t/'.streamlit/config.toml')
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
 log=open(r/'docs/handover/evidence/isolated-startup.log','w')
 p=subprocess.Popen([str(r/'.venv/bin/python'),'-m','streamlit','run','app.py','--server.address=127.0.0.1','--server.port=18501','--server.headless=true','--browser.gatherUsageStats=false'],cwd=t,env=env,stdout=log,stderr=subprocess.STDOUT)
 try:
  for i in range(40):
   try:
    with urllib.request.urlopen('http://127.0.0.1:18501/_stcore/health',timeout=1) as q:
     out={'status':'Pass','http_status':q.status,'health':q.read().decode(),'isolated_copy':True,'models_loaded':False,'limitation':'HTTP readiness only; Streamlit browser session execution is covered by AppTest, not this health endpoint.'};break
   except Exception:time.sleep(.25)
  else:out={'status':'Blocked','error':'Server not ready within 10 seconds','returncode':p.poll()}
 finally:
  p.terminate()
  try:p.wait(timeout=5)
  except subprocess.TimeoutExpired:p.kill();p.wait()
  log.close()
Path('docs/handover/evidence/isolated-startup.json').write_text(json.dumps(out,indent=2))
print(out)
