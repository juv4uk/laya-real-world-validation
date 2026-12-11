from laya.router import Router
r = Router(models={}, device="cpu", max_loaded=1, default="multilingual", auto_task_detection=False)
print("loaded attr:", hasattr(r, 'loaded'))
print("loaded type:", type(r.loaded) if hasattr(r, 'loaded') else 'N/A')
if hasattr(r, 'loaded'):
    print("loaded value:", r.loaded)
print("registered attr:", hasattr(r, 'registered'))
print("registered type:", type(r.registered) if hasattr(r, 'registered') else 'N/A')
if hasattr(r, 'registered'):
    print("registered value:", r.registered())
print("vars:", [k for k in dir(r) if not k.startswith('__')])