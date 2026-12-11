import sys
sys.path.insert(0, '.')
import laya
print('Laya version:', laya.__version__)
from laya.router import Router
r = Router(models={}, device='cpu', max_loaded=1, default='multilingual', auto_task_detection=False)
print('loaded attr type:', type(r.loaded))
print('loaded value:', r.loaded)
print('registered attr type:', type(r.registered))
print('registered value:', r.registered)